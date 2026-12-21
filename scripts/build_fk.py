"""Compile the optional, original Paper adapter offline. Requires JDK 17+.

Only MineControl classes enter the output. The minimal compile-time declarations
below describe the public Bukkit ABI used by Steward. They never enter the JAR.
Use a real matching API classpath with MINECONTROL_BUKKIT_API when available.
"""

import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend/src/minecontrol/MineControlFK.jar"
HEADERS = {
    "plugin.Plugin": "interface Plugin {}",
    "plugin.PluginManager": "interface PluginManager {void registerEvents(Listener l,Plugin p);}",
    "plugin.java.JavaPlugin": """abstract class JavaPlugin implements Plugin {
        public void onEnable() {}
        public abstract boolean onCommand(CommandSender s,Command c,String l,String[] a);
        public native java.io.File getDataFolder();
        public native Server getServer();
        public native java.util.logging.Logger getLogger();
    }""",
    "command.CommandSender": "interface CommandSender {}",
    "command.ConsoleCommandSender": "interface ConsoleCommandSender extends CommandSender {}",
    "command.Command": "abstract class Command {}",
    "event.EventPriority": "enum EventPriority { MONITOR }",
    "event.EventHandler": "@interface EventHandler {EventPriority priority();boolean ignoreCancelled();}",
    "event.Listener": "interface Listener {}",
    "event.player.PlayerCommandPreprocessEvent": """class PlayerCommandPreprocessEvent {
        public native Player getPlayer(); public native String getMessage();
    }""",
    "Server": """interface Server {
        PluginManager getPluginManager(); ConsoleCommandSender getConsoleSender();
        java.util.List<World> getWorlds(); java.util.Collection<? extends Player> getOnlinePlayers();
    }""",
    "World": """interface World {
        enum Environment { NORMAL, NETHER, THE_END }
        java.util.UUID getUID(); Environment getEnvironment(); boolean isChunkLoaded(int x,int z);
        Block getBlockAt(int x,int y,int z);
    }""",
    "entity.Player": """interface Player {
        boolean isOp(); World getWorld(); Block getTargetBlockExact(int n); Location getLocation(); String getName();
    }""",
    "Location": "class Location {public native int getBlockX(); public native int getBlockY(); public native int getBlockZ();}",
    "block.Block": "interface Block {World getWorld(); int getX(); int getY(); int getZ(); BlockState getState();}",
    "block.BlockState": "interface BlockState {}",
    "loot.LootTable": "interface LootTable {}",
    "block.Chest": """interface Chest extends BlockState {
        Inventory getInventory(); Inventory getBlockInventory(); org.bukkit.loot.LootTable getLootTable();
    }""",
    "inventory.Inventory": """interface Inventory {
        int getSize(); java.util.List<?> getViewers(); ItemStack[] getContents(); void setContents(ItemStack[] items);
    }""",
    "inventory.ItemStack": """class ItemStack {
        public ItemStack(Material m,int n) {} public native ItemStack clone();
        public native boolean hasItemMeta(); public native Material getType(); public native int getAmount();
    }""",
    "Material": """enum Material {;
        public static native Material matchMaterial(String name);
        public native boolean isItem(); public native boolean isAir(); public native int getMaxStackSize();
    }""",
}


def build(target: Path = OUT) -> bool:
    compiler = shutil.which("javac.exe" if os.name == "nt" else "javac")
    if not compiler:
        print("Optional Paper adapter requires a JDK (17+).")
        return False
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        args = [
            compiler,
            "--release",
            "17",
            "-encoding",
            "UTF-8",
            "-proc:none",
            "-d",
            str(root),
        ]
        if api := os.getenv("MINECONTROL_BUKKIT_API"):
            args.extend(["-classpath", api])
        else:
            imports = "".join(
                "import org.bukkit" + p + ".*;"
                for p in (
                    "",
                    ".plugin",
                    ".command",
                    ".event",
                    ".entity",
                    ".block",
                    ".inventory",
                )
            )
            for name, body in HEADERS.items():
                package, _, leaf = name.rpartition(".")
                file = root / (leaf + ".java")
                header = "package org.bukkit" + ("." + package if package else "") + ";"
                file.write_text(
                    header
                    + imports
                    + (
                        "@java.lang.annotation.Retention(java.lang.annotation.RetentionPolicy.RUNTIME) "
                        if name == "event.EventHandler"
                        else ""
                    )
                    + "public "
                    + body,
                    encoding="utf-8",
                )
                args.append(str(file))
        subprocess.run([*args, str(ROOT / "paper/Steward.java")], check=True)
        with zipfile.ZipFile(root / "module.jar", "w", zipfile.ZIP_DEFLATED) as jar:
            jar.write(ROOT / "paper/plugin.yml", "plugin.yml")
            for file in sorted((root / "minecontrol").glob("Steward*.class")):
                jar.write(file, "minecontrol/" + file.name)
        shutil.copyfile(root / "module.jar", target)
    return True


if __name__ == "__main__":
    build()
