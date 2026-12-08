"""Creating a server: check what it needs, then record it.

Before anything is written, the version must exist with a server, the chosen
software must publish a jar for it (Paper: a stable build; Fabric: a profile
for the version; NeoForge: a stable build; Forge: a recommended build), and a Java LTS
must be recent enough. The server then runs on that LTS (ADR 0013); the Java
runtime itself is installed separately, from the Java page.
"""

from dataclasses import replace

from minecontrol.db.models import Server, ServerSoftware
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.forge import ForgeCatalog
from minecontrol.services.java_selection import JavaSelector, required_major
from minecontrol.services.neoforge import NeoForgeCatalog
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.server_files import ServerJarResolver
from minecontrol.services.servers import NewServer, ServerService


class ServerCreation:
    def __init__(
        self,
        servers: ServerService,
        mojang: MojangCatalog,
        paper: PaperCatalog,
        fabric: FabricCatalog,
        java: JavaSelector,
        neoforge: NeoForgeCatalog | None = None,
        forge: ForgeCatalog | None = None,
    ) -> None:
        self.servers = servers
        self.mojang = mojang
        self.paper = paper
        self.fabric = fabric
        self.java = java
        self.neoforge = neoforge
        self.forge = forge

    def create(self, new: NewServer, *, loader: str | None = None) -> Server:
        """Validate against the catalogue, pick the Java LTS, then record the server.

        ``new.java_major`` and ``new.software_build`` are ignored: they come
        from the catalogue, never from the caller. ``loader`` is a modpack's
        own loader version (Fabric, NeoForge or Forge), installed as is.
        """
        version = new.minecraft_version.strip()
        resolver = ServerJarResolver(
            self.mojang, self.paper, self.fabric, self.neoforge, self.forge
        )
        jar = resolver.resolve(new.software, version, loader=loader)
        mojang_java = self.mojang.version(version).java_major
        paper_minimum = (
            self.paper.version(version).java_minimum
            if new.software is ServerSoftware.PAPER
            else None
        )
        choice = self.java.choose(required_major(mojang_java, paper_minimum))
        if choice.recommended is None:
            raise RuleViolationError(
                "java_not_available", "No Java LTS release is recent enough for this version."
            )
        return self.servers.create(
            replace(
                new,
                minecraft_version=version,
                java_major=choice.recommended,
                software_build=jar.build,
            )
        )
