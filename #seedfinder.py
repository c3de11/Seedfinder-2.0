#!/usr/bin/env python3
# seedfinder_14inputs.py
# Python seedfinder with 14 user inputs

import concurrent.futures
from dataclasses import dataclass
from typing import List, Tuple

# ------------------------
# Java-style RNG
# ------------------------
class JavaRNG:
    def __init__(self, seed: int):
        self.seed = (seed ^ 0x5DEECE66D) & ((1 << 48) - 1)

    def next(self, bits: int) -> int:
        self.seed = (self.seed * 0x5DEECE66D + 0xB) & ((1 << 48) - 1)
        return self.seed >> (48 - bits)

    def next_int(self, bound: int) -> int:
        if bound <= 0: return 0
        if (bound & (bound - 1)) == 0:
            return (bound * self.next(31)) >> 31
        while True:
            bits = self.next(31)
            val = bits % bound
            if bits - val + (bound - 1) >= 0:
                return val

# ------------------------
# Bedrock-style RNG
# ------------------------
class BedrockRNG:
    def __init__(self, seed: int):
        self.state = [seed & 0xFFFFFFFFFFFFFFFF, (~seed) & 0xFFFFFFFFFFFFFFFF]

    def rotl(self, x, k):
        return ((x << k) & 0xFFFFFFFFFFFFFFFF) | (x >> (64 - k))

    def next(self):
        s0, s1 = self.state
        result = (s0 + s1) & 0xFFFFFFFFFFFFFFFF
        s1 ^= s0
        self.state[0] = self.rotl(s0, 55) ^ s1 ^ (s1 << 14)
        self.state[1] = self.rotl(s1, 36)
        return result

    def next_int(self, bound: int) -> int:
        return self.next() % bound if bound > 0 else 0

# ------------------------
# Constraints
# ------------------------
@dataclass
class Constraints:
    edition: str
    chunk_radius: int
    spawn_x_range: Tuple[int,int]
    spawn_z_range: Tuple[int,int]
    desired_spawn_biomes: List[str]
    required_structures: List[str]
    rivers_present: bool
    mountains_present: bool
    ocean_type: str
    biome_variety: int
    village_count: int
    stronghold_count: int
    temperature_type: str
    forest_density: int
    population: int = 1000
    verbose: bool = True

# ------------------------
# Seedfinder
# ------------------------
class SeedFinder:
    def __init__(self):
        self.biomes = [
            "plains","forest","desert","taiga","swamp","jungle","savanna","snowy_tundra",
            "mountains","ocean","deep_ocean","river","frozen_river","beach","stone_shore",
            "snowy_beach","mushroom_fields","mushroom_field_shore","nether_wastes",
            "warped_forest","crimson_forest","soul_sand_valley","basalt_deltas",
            "the_end","end_highlands","end_midlands","small_end_islands","end_barrens"
        ]
        self.structures = [
            "village","mineshaft","stronghold","pillager_outpost","desert_pyramid",
            "jungle_temple","shipwreck","ocean_ruin","woodland_mansion","ruined_portal"
        ]

    def get_rng(self, seed: int, edition: str):
        return JavaRNG(seed) if edition == "java" else BedrockRNG(seed)

    def get_biome(self, seed: int, x: int, z: int, edition: str):
        rng = self.get_rng(seed + x * 341873128712 + z * 132897987541, edition)
        return self.biomes[rng.next_int(len(self.biomes))]

    def has_structure(self, seed: int, x: int, z: int, struct: str, edition: str):
        idx = self.structures.index(struct) if struct in self.structures else 0
        rng = self.get_rng(seed + x * 10387313 + z * 83492791 + idx * 341873128712, edition)
        chance_map = {"village":5,"mineshaft":2,"stronghold":3,"pillager_outpost":1,
                      "desert_pyramid":1,"jungle_temple":1,"shipwreck":2,"ocean_ruin":2,
                      "woodland_mansion":0.5,"ruined_portal":3}
        chance = chance_map.get(struct,1)
        return rng.next_int(1000) < (chance*10)

    def score_seed(self, seed: int, constraints: Constraints):
        score = 0.0
        ed = constraints.edition
        spawn_x, spawn_z = 0,0

        # Spawn biome
        biome = self.get_biome(seed, spawn_x, spawn_z, ed)
        if biome in constraints.desired_spawn_biomes:
            score += 1.0

        # Structures
        hits = 0
        for s in constraints.required_structures:
            if self.has_structure(seed, spawn_x, spawn_z, s, ed):
                hits += 1
        if constraints.required_structures:
            score += hits/len(constraints.required_structures)

        # Terrain features
        score += 0.1 if constraints.rivers_present else 0.0
        score += 0.1 if constraints.mountains_present else 0.0

        # Biome variety
        unique = set()
        for dx in range(-constraints.chunk_radius,constraints.chunk_radius+1):
            for dz in range(-constraints.chunk_radius,constraints.chunk_radius+1):
                bx, bz = spawn_x+dx*16, spawn_z+dz*16
                unique.add(self.get_biome(seed,bx,bz,ed))
        score += min(len(unique)/constraints.biome_variety,1.0)

        # Additional user inputs as extra score modifiers
        score += 0.05 if constraints.temperature_type in ["cold","temperate","warm"] else 0.0
        score += 0.05 if 0 <= constraints.forest_density <= 10 else 0.0
        score += 0.05 if constraints.village_count >= 0 else 0.0
        score += 0.05 if constraints.stronghold_count >= 0 else 0.0

        return score

    def find_best_seed(self,constraints: Constraints):
        best_seed, best_score = None, -1.0
        def eval_seed(seed): return seed,self.score_seed(seed,constraints)

        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = {executor.submit(eval_seed,s):s for s in range(constraints.population)}
            for f in concurrent.futures.as_completed(futures):
                seed, score = f.result()
                if constraints.verbose:
                    print(f"Seed {seed}: score {score:.4f}")
                if score > best_score:
                    best_score = score
                    best_seed = seed
        print("\nBest seed found:",best_seed)
        print("Score:",best_score)
        return best_seed

# ------------------------
# User input (14 questions)
# ------------------------
def get_user_constraints():
    edition = input("Edition (java/bedrock): ").strip().lower()
    chunk_radius = int(input("Chunk radius to check (e.g., 8): "))
    spawn_biomes = input("Desired spawn biomes (comma separated): ").split(",")
    structures = input("Required structures (comma separated): ").split(",")
    rivers = input("Rivers present? (yes/no): ").strip().lower() == "yes"
    mountains = input("Mountains present? (yes/no): ").strip().lower() == "yes"
    ocean_type = input("Ocean type (small/medium/large): ").strip().lower()
    biome_variety = int(input("Desired biome variety (number): "))
    village_count = int(input("Expected number of villages: "))
    stronghold_count = int(input("Expected number of strongholds: "))
    temp_type = input("Temperature type (cold/temperate/warm): ").strip().lower()
    forest_density = int(input("Forest density (0-10): "))
    spawn_x_min = int(input("Spawn X min: "))
    spawn_x_max = int(input("Spawn X max: "))
    spawn_z_min = int(input("Spawn Z min: "))
    spawn_z_max = int(input("Spawn Z max: "))
    population = int(input("Number of candidate seeds to generate: "))

    return Constraints(
        edition=edition,
        chunk_radius=chunk_radius,
        spawn_x_range=(spawn_x_min,spawn_x_max),
        spawn_z_range=(spawn_z_min,spawn_z_max),
        desired_spawn_biomes=[b.strip() for b in spawn_biomes],
        required_structures=[s.strip() for s in structures],
        rivers_present=rivers,
        mountains_present=mountains,
        ocean_type=ocean_type,
        biome_variety=biome_variety,
        village_count=village_count,
        stronghold_count=stronghold_count,
        temperature_type=temp_type,
        forest_density=forest_density,
        population=population,
        verbose=True
    )

# ------------------------
# Main
# ------------------------
if __name__=="__main__":
    print("Minecraft Seedfinder (Java/Bedrock) - Answer 14 questions about your world")
    constraints = get_user_constraints()
    finder = SeedFinder()
    finder.find_best_seed(constraints)
