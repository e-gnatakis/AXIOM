"""A fixed classical Paley(17) lower-bound replay; no external inputs or code."""
from itertools import combinations
import json
from math import comb

N = 17
VERTICES = tuple(range(N))
FLIPPED_EDGE = (2, 9)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def replay():
    residues = {(x * x) % N for x in range(1, N)}
    edges = tuple(combinations(VERTICES, 2))

    def red(a, b):
        require(a != b, "loops are outside the complete graph")
        return (a - b) % N in residues

    require(len(residues) == 8 and 0 not in residues, "nonzero residue set mismatch")
    require(all(red(a, b) == red(b, a) for a, b in edges), "color asymmetry")
    require(3 not in residues and len({3 * a % N for a in VERTICES}) == N,
            "color-swap candidate is not a nonsquare bijection")
    require(all(red(3*a % N, 3*b % N) != red(a, b) for a, b in edges),
            "multiplication by 3 does not interchange all colors")
    red_edges = [edge for edge in edges if red(*edge)]
    affine_pairs = 0
    for u, v in red_edges:
        inverse = pow((v-u) % N, -1, N)
        image = tuple((w-u)*inverse % N for w in VERTICES)
        require(len(set(image)) == N and image[u] == 0 and image[v] == 1,
                "affine normalization fails endpoints or bijection")
        for a, b in edges:
            require(red(a, b) == red(image[a], image[b]), "affine color mismatch")
            affine_pairs += 1

    common = [w for w in VERTICES if w not in (0, 1) and red(0, w) and red(1, w)]
    local_pairs = tuple(combinations(common, 2))
    require(common == [2, 9, 16] and all(not red(a, b) for a, b in local_pairs),
            "normalized common-neighbor result differs")

    def census(flip):
        histogram = [0] * 7
        red_cliques, blue_cliques = [], []
        for quad in combinations(VERTICES, 4):
            count = 0
            for edge in combinations(quad, 2):
                count += int(red(*edge) ^ (edge == flip))
            histogram[count] += 1
            if count == 0:
                blue_cliques.append(list(quad))
            if count == 6:
                red_cliques.append(list(quad))
        require(sum(histogram) == comb(N, 4), "incomplete four-set census")
        return {"four_sets_checked": sum(histogram),
                "histogram_by_red_edge_count_0_to_6": histogram,
                "red_K4s": red_cliques, "blue_K4s": blue_cliques}

    original = census(None)
    require(not original["red_K4s"] and not original["blue_K4s"],
            "positive coloring is not a lower-bound witness")
    require(not red(*FLIPPED_EDGE), "negative control must flip a blue edge")
    flipped = census(FLIPPED_EDGE)
    require([0, 1, 2, 9] in flipped["red_K4s"], "negative control did not create its target")
    return {"vertices": list(VERTICES), "nonzero_square_residues": sorted(residues),
            "edge_count": len(edges), "red_edge_count": len(red_edges),
            "color_swap_multiplier": 3, "color_swap_edges_checked": len(edges),
            "red_edge_affine_maps_checked": len(red_edges),
            "affine_edge_checks": affine_pairs, "normalized_red_edge": [0, 1],
            "common_red_neighbors": common,
            "common_neighbor_pairs_original_blue": [list(e) for e in local_pairs],
            "positive_coloring": original,
            "negative_control": {"edge_flipped_blue_to_red": list(FLIPPED_EDGE), **flipped},
            "lower_bound": 18, "upper_bound_established": False,
            "full_ramsey_value_established": False, "native_axiom_profile_executed": False,
            "original_discovery_claimed": False, "canonical_promotion_authorized": False}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, separators=(",", ":"), ensure_ascii=False))
