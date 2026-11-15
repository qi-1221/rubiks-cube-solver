"""Virtual 3x3 Rubik's cube, represented as a 54-character facelet string.
 
State format (Kociemba order): U R F D L B, nine stickers per face.
    indices  0-8   U face
             9-17  R face
             18-26 F face
             27-35 D face
             36-44 L face
             45-53 B face
 
Permutation convention used everywhere in this file:
    new_state[i] = old_state[perm[i]]
i.e. perm[i] tells you WHERE THE STICKER NOW AT POSITION i CAME FROM.
 
Cycle convention for cycles_to_perm():
    the cycle (a, b, c, d) means the sticker at a moves to b, b moves to c,
    c moves to d, and d moves to a.
"""
import random

SOLVED = "UUUUUUUUURRRRRRRRRFFFFFFFFFDDDDDDDDDLLLLLLLLLBBBBBBBBB"
FACES = "URFDLB"
FACE_OFFSET = {face: 9 * i for i, face in enumerate(FACES)}
CENTERS = [4, 13, 22, 31, 40, 49]

BASE_CYCLES: dict[str, list[tuple[int, int, int, int]]] = {
    "U": [(0, 2, 8, 6), (1, 5, 7, 3), (9, 18, 36, 45), (10, 19, 37, 46), (11, 20, 38, 47)],  
    "R": [(9, 11, 17, 15), (10, 14, 16, 12), (2, 51, 29, 20), (5, 48, 32, 23), (8, 45, 35, 26)],
    "F": [(18, 20, 26, 24), (19, 23, 25, 21), (6, 9, 29, 44), (7, 12, 28, 41), (8, 15, 27, 38)],  
    "D": [(27, 29, 35, 33), (28, 32, 34, 30), (24, 15, 51, 42), (25, 16, 52, 43), (26, 17, 53, 44)], 
    "L": [(36, 38, 44, 42), (37, 41, 43, 39), (0, 18, 27, 53), (3, 21, 30, 50), (6, 24, 33, 47)],  
    "B": [(45, 47, 53, 51), (46, 50, 52, 48), (2, 36, 33, 17), (1, 39, 34, 14), (0, 42, 35, 11)],  
}

def cycles_to_perm(cycles: list[tuple[int, ...]]) -> list[int]:
    """
    Convert a list of cycles to a permutation list.
    """
    perm  = list(range(54))
    for cycle in cycles:
        n = len(cycle)
        for i in range(n):
            from_index = cycle[i]
            to_index = cycle[(i + 1) % n]
            perm[to_index] = from_index
    return perm

def invert_perm(perm: list[int]) -> list[int]:
    """
    Invert a permutation list.
    """
    inv = [0] * len(perm)
    for i, p in enumerate(perm):
        inv[p] = i
    return inv

def is_valid_perm(perm: list[int]) -> bool:
    """
    Check if a permutation list is valid (contains all indices from 0 to 53).
    """
    return sorted(perm) == list(range(54))

def compose_perms(perm1: list[int], perm2: list[int]) -> list[int]:
    """
    Compose two permutation lists.
    """
    return [perm1[perm2[i]] for i in range(len(perm1))]

def build_all_moves() -> dict[str, list[int]]:
    """
    Build a dictionary of all face turn permutations.
    """
    all_moves = {}
    for face, cycles in BASE_CYCLES.items():
        perm = cycles_to_perm(cycles)
        all_moves[face] = perm
        all_moves[face + "'"] = invert_perm(perm)
        all_moves[face + "2"] = compose_perms(perm, perm)
    return all_moves
MOVES = build_all_moves()

def seperate_moves(moves: str) -> list[str]:
    """
    Separate a string of moves into a list of individual moves.
    Example: "U R' F2" -> ["U", "R'", "F2"]
    """
    move = moves.split()
    for m in move:
        if m not in MOVES:
            raise ValueError(f"Invalid move: {m}")
    return move

def apply_perm(state: str, perm: list[int]) -> str:
    """
    Apply a permutation to a cube state.
    """
    return ''.join(state[perm[i]] for i in range(54))

def apply_moves(state: str, moves: str) -> str:
    """
    Apply a sequence of moves to a cube state.
    """
    for move in seperate_moves(moves):
        state = apply_perm(state, MOVES[move])
    return state

def is_solved(state: str) -> bool:
    """
    Check if the cube state is solved.
    """
    return state == SOLVED


def random_scramble(length: int = 20, rng = None) -> str:
    """
    Generate a random scramble of the cube.
    """
    rng = rng or random.Random()
    moves = list(MOVES.keys())
    scramble = []
    last_move = None
    for _ in range(length):
        move = random.choice(moves)
        while last_move and (move[0] == last_move[0]):
            move = random.choice(moves)
        scramble.append(move)
        last_move = move
    return ' '.join(scramble)


