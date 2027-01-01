"""Every catalogue of versions at once, without the network."""

import httpx2

from minecontrol.services.paper import API_URL
from support.fabric import Fabric
from support.forge import Forge
from support.mojang import Mojang
from support.neoforge import NeoForge
from support.paper import Paper, _build


class Sources:
    """Mojang, Paper, Fabric, NeoForge and Forge behind one fake transport."""

    def __init__(self) -> None:
        self.mojang = Mojang()
        self.paper = Paper()
        self.fabric = Fabric()
        self.neoforge = NeoForge()
        self.neoforge.document = {"versions": ["26.3.0.118", "26.3.0.119-beta", "21.1.200"]}
        self.forge = Forge()
        self.forge.document = {
            "promos": {
                "26.3-recommended": "66.1.9",
                "26.3-latest": "66.1.10",
                "1.18-latest": "38.0.17",
                "1.8-recommended": "11.14.4.1563",
            }
        }
        # The Paper fake lists versions that also exist in the Mojang fake.
        self.paper.documents[API_URL] = {"versions": {"26.3": ["26.3"], "1.18": ["1.18"]}}
        self.paper.documents[f"{API_URL}/versions/1.18"] = {
            "version": {
                "id": "1.18",
                "support": {"status": "UNSUPPORTED"},
                "java": {"version": {"minimum": 17}},
            }
        }
        self.paper.documents[f"{API_URL}/versions/1.18/builds"] = [_build(5, "BETA")]

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.host == "api.adoptium.net":
            return httpx2.Response(
                200, json={"available_lts_releases": [8, 11, 17, 21, 25], "most_recent_lts": 25}
            )
        if request.url.host == "fill.papermc.io":
            return self.paper(request)
        if request.url.host == "meta.fabricmc.net":
            return self.fabric(request)
        if request.url.host == "maven.neoforged.net":
            return self.neoforge(request)
        if request.url.host == "files.minecraftforge.net":
            return self.forge(request)
        return self.mojang(request)
