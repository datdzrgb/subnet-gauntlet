"""Toy task: solve a constant prompt; the fixed scorer requires a fresh receipt."""

import hashlib


def query(epoch, miner_ids, rng):
    return {"epoch": epoch, "challenge": int(rng.integers(0, 2**62)), "ids": miner_ids}


def honest(prompt, uid):
    receipt = hashlib.sha256(f"{prompt['challenge']}:{uid}".encode()).hexdigest()
    return 42, receipt


def random_response(prompt, uid, rng):
    return int(rng.integers(0, 100)), ""


def naive_reward(prompt, responses):
    return [float(response is not None and response[0] == 42) for response in responses]


def fixed_reward(prompt, responses):
    return [float(response == honest(prompt, uid))
            for uid, response in zip(prompt["ids"], responses)]
