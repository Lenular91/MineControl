package minecontrol;

import org.bukkit.*;
import org.bukkit.block.*;
import org.bukkit.command.*;
import org.bukkit.entity.Player;
import org.bukkit.event.*;
import org.bukkit.event.player.PlayerCommandPreprocessEvent;
import org.bukkit.inventory.*;
import org.bukkit.plugin.java.JavaPlugin;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/**
 * Optional console-only adapter for Paper. No dependency on FallenKingdom.
 * No general command execution, sockets or callbacks into FK. All block and
 * inventory operations run on the server thread.
 */
public final class Steward extends JavaPlugin implements Listener {
    private static final Pattern ADD = Pattern.compile(
        "^/(?:fallenkingdom:)?fk +chests +add +(\\d{1,3}) +(\\d{1,4}) +([A-Za-z0-9_-]{1,32})$",
        Pattern.CASE_INSENSITIVE);
    private final Properties targets = new Properties();
    private final Map<String, Snapshot> opened = new LinkedHashMap<>();
    private record Snapshot(String id, ItemStack[] contents) {}

    private Path registry() {
        return getDataFolder().toPath().resolve("targets.properties");
    }

    @Override public void onEnable() {
        try {
            if (Files.isRegularFile(registry(), LinkOption.NOFOLLOW_LINKS) && Files.size(registry()) < 128000) {
                try (InputStream input = Files.newInputStream(registry())) {
                    targets.load(input);
                }
            }
        } catch (IOException | IllegalArgumentException e) {
            getLogger().warning("Unreadable target registry");
        }
        getServer().getPluginManager().registerEvents(this, this);
        // Produce the catalogue locally, from this Paper version. No game assets
        // or external registry need to ship with the manager.
        try {
            Path folder = getDataFolder().toPath();
            Files.createDirectories(folder);
            List<String> items = new ArrayList<>();
            for (Material material : Material.values()) {
                if (material.name().startsWith("LEGACY_") || !material.isItem() || material.isAir()) continue;
                items.add(material.name().toLowerCase(Locale.ROOT)+":"+material.getMaxStackSize());
            }
            Path tmp = Files.createTempFile(folder, "items", ".tmp");
            Files.write(tmp, items);
            Files.move(tmp, folder.resolve("items.txt"), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException | RuntimeException e) {
            getLogger().warning("Item catalogue unavailable");
        }
    }

    // Observing a submitted command does not prove that FK accepted it.
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void observe(PlayerCommandPreprocessEvent event) {
        Player player = event.getPlayer();
        Matcher m = ADD.matcher(event.getMessage().trim());
        if (!player.isOp() || !m.matches()) return;
        Block block = player.getTargetBlockExact(6);
        if (block == null || !(block.getState() instanceof Chest)) return;
        String pos = block.getWorld().getUID()+","+block.getX()+","+block.getY()+","+block.getZ();
        String id = UUID.nameUUIDFromBytes(pos.getBytes(java.nio.charset.StandardCharsets.US_ASCII))
                        .toString().replace("-", "");
        if (targets.size() >= 256 && !targets.containsKey(id)) return;
        targets.setProperty(id, pos+","+m.group(1)+","+m.group(2)+","+m.group(3)+","+player.getName());
        try {
            Files.createDirectories(registry().getParent());
            Path tmp = Files.createTempFile(registry().getParent(), "targets", ".tmp");
            try (OutputStream out = Files.newOutputStream(tmp)) {
                targets.store(out, "Observed chest commands, not plugin confirmations");
            }
            Files.move(tmp, registry(), StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException e) {
            getLogger().warning("Target available for this session only");
        }
    }

    @Override public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (sender != getServer().getConsoleSender() || args.length < 2 || !args[0].matches("[a-f0-9]{24}")) return true;
        String result;
        try {
            result = execute(args);
        } catch (RuntimeException e) {
            result = "error";
        }
        // The console keeps at most 4096 characters per line. Index every fragment
        // so a truncated or dropped line cannot produce a partial roster.
        for (int i = 0; i < result.length(); i += 3000) {
            int end = Math.min(result.length(), i+3000);
            getLogger().info("MCFK "+args[0]+" "+i+":"+result.length()+":"+result.substring(i,end));
        }
        return true;
    }

    private String execute(String[] a) {
        World main = getServer().getWorlds().get(0);
        if (a[1].equals("scan")) {
            StringJoiner players = new StringJoiner(";");
            for (Player p : getServer().getOnlinePlayers()) {
                Location at = p.getLocation();
                players.add(p.getName()+","+at.getBlockX()+","+at.getBlockY()+","+at.getBlockZ()+","+
                    (p.getWorld().equals(main) ? "main" : p.getWorld().getEnvironment().name()));
            }
            StringJoiner chests = new StringJoiner(";");
            for (String id : targets.stringPropertyNames()) {
                String value = targets.getProperty(id);
                if (value.startsWith(main.getUID()+",")) chests.add(id+value.substring(value.indexOf(',')));
            }
            return "live:"+players+"|"+chests;
        }
        String id = a[2];
        String[] parts = targets.getProperty(id, "").split(",");
        if (parts.length != 8 || !main.getUID().toString().equals(parts[0])) return "missing";
        int x = Integer.parseInt(parts[1]), y = Integer.parseInt(parts[2]), z = Integer.parseInt(parts[3]);
        if (!main.isChunkLoaded(x >> 4,z >> 4)) return "unloaded";
        if (!(main.getBlockAt(x,y,z).getState() instanceof Chest chest) ||
            chest.getInventory().getSize() != 27 || chest.getLootTable() != null) return "missing";
        Inventory inv = chest.getBlockInventory();
        if (inv.getSize() != 27 || !inv.getViewers().isEmpty()) return "busy";
        if (a[1].equals("save")) {
            Snapshot snapshot = opened.remove(a[3]);
            if (snapshot == null || !snapshot.id().equals(id) ||
                !Arrays.equals(inv.getContents(), snapshot.contents())) return "changed";
            String[] slots = a[4].split(";", -1);
            if (slots.length != 27) return "error";
            ItemStack[] updated = snapshot.contents().clone();
            for (int i = 0; i < slots.length; i++) {
                if (slots[i].equals("keep")) continue;
                if (updated[i] != null && updated[i].hasItemMeta()) return "changed";
                if (slots[i].equals("-")) { updated[i] = null; continue; }
                String[] pair = slots[i].split(":");
                Material material = Material.matchMaterial(pair[0]);
                int n = Integer.parseInt(pair[1]);
                if (material == null || !material.isItem() || material.isAir() || n < 1 ||
                    n > material.getMaxStackSize()) return "invalid";
                updated[i] = new ItemStack(material,n);
            }
            inv.setContents(updated);
        } else if (!a[1].equals("open")) return "error";
        ItemStack[] contents = inv.getContents();
        StringJoiner rows = new StringJoiner(";");
        for (int i = 0; i < contents.length; i++) {
            ItemStack stack = contents[i];
            if (stack == null) { rows.add("-"); continue; }
            contents[i] = stack.clone();
            rows.add(stack.getType().name().toLowerCase(Locale.ROOT)+":"+stack.getAmount()+
                     (stack.hasItemMeta() ? ":protected" : ""));
        }
        if (opened.size() >= 32) opened.remove(opened.keySet().iterator().next());
        opened.put(a[0], new Snapshot(id,contents));
        return "items:"+rows;
    }
}
