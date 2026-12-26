#!/usr/bin/env python3
"""SPRT pentanomial sur les paires miroir d'un duel de traversal-arena.

Usage : python3 tools/arena_sprt.py duel.log [--elo0 0] [--elo1 40]
        [--draw-rate 0.10] [--alpha 0.05] [--beta 0.05]

Plusieurs journaux peuvent être fournis ; chacun doit contenir un nombre pair de
parties. Le taux de nulles est fixe sous H0 et H1. Les seuils par défaut
correspondent à alpha = beta = 5 %.
"""

import argparse
import math
import re

GAME_RE = re.compile(r"^partie\s+(\d+)\s+:\s+[AB] en rouge,\s+(A gagne|B gagne|nulle)\b")


def read_log(path):
    games = {}
    faults = [0, 0]
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            match = GAME_RE.match(line)
            if match:
                number = int(match.group(1))
                if number in games:
                    raise ValueError(f"{path}: partie {number} dupliquée")
                games[number] = {"A gagne": 1.0, "B gagne": 0.0, "nulle": 0.5}[match.group(2)]
            if " — A :" in line:
                faults[0] += 1
            if " — B :" in line:
                faults[1] += 1
    numbers = sorted(games)
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"{path}: numérotation des parties non contiguë")
    if len(numbers) % 2:
        raise ValueError(f"{path}: nombre impair de parties, paire miroir incomplète")
    return [games[number] for number in numbers], faults


def pair_probabilities(elo, draw_rate):
    score = 1.0 / (1.0 + 10.0 ** (-elo / 400.0))
    win = (1.0 - draw_rate) * score
    loss = (1.0 - draw_rate) * (1.0 - score)
    draw = draw_rate
    return [
        loss * loss,
        2.0 * loss * draw,
        draw * draw + 2.0 * win * loss,
        2.0 * win * draw,
        win * win,
    ]


def pair_category(first, second):
    return round(2.0 * (first + second))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+")
    parser.add_argument("--elo0", type=float, default=0.0)
    parser.add_argument("--elo1", type=float, default=40.0)
    parser.add_argument("--draw-rate", type=float, default=0.10)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--beta", type=float, default=0.05)
    args = parser.parse_args()
    if args.elo1 <= args.elo0:
        parser.error("--elo1 doit être supérieur à --elo0")
    if not 0.0 < args.draw_rate < 1.0:
        parser.error("--draw-rate doit être dans ]0, 1[")
    if not 0.0 < args.alpha < 1.0 or not 0.0 < args.beta < 1.0:
        parser.error("--alpha et --beta doivent être dans ]0, 1[")

    results = []
    faults = [0, 0]
    for path in args.logs:
        current, current_faults = read_log(path)
        results.extend(current)
        faults = [faults[i] + current_faults[i] for i in range(2)]
    if not results:
        parser.error("aucune partie trouvée dans les journaux")

    under_h0 = pair_probabilities(args.elo0, args.draw_rate)
    under_h1 = pair_probabilities(args.elo1, args.draw_rate)
    lower = math.log(args.beta / (1.0 - args.alpha))
    upper = math.log((1.0 - args.beta) / args.alpha)
    llr = 0.0
    penta = [0] * 5
    stopped = len(results)
    decision = "INCONCLUSIF"
    for index in range(0, len(results), 2):
        category = pair_category(results[index], results[index + 1])
        penta[category] += 1
        llr += math.log(under_h1[category] / under_h0[category])
        if llr >= upper:
            stopped = index + 2
            decision = "H1 ACCEPTÉE (gain)"
            break
        if llr <= lower:
            stopped = index + 2
            decision = "H0 ACCEPTÉE (pas de gain)"
            break

    analysed = results[:stopped]
    wins = sum(result == 1.0 for result in analysed)
    losses = sum(result == 0.0 for result in analysed)
    draws = sum(result == 0.5 for result in analysed)
    score = (wins + 0.5 * draws) / stopped
    elo = 400.0 * math.log10(score / (1.0 - score)) if 0.0 < score < 1.0 else float("inf")
    print(f"Journal : {len(results)} parties · fautes A/B : {faults[0]}/{faults[1]}")
    print(
        f"SPRT pentanomial : H0={args.elo0:g} Elo, H1={args.elo1:+g} Elo, "
        f"nulles={args.draw_rate:.3f}, alpha={args.alpha:g}, beta={args.beta:g}"
    )
    print(
        f"Arrêt à {stopped} parties ({stopped // 2} paires) : {decision} · "
        f"LLR={llr:.3f} (seuils {lower:.3f}/{upper:.3f})"
    )
    print(f"Score A : {wins}V-{losses}D-{draws}N · Elo ponctuel {elo:+.1f}")
    print(f"Pentanomial LL/LT/TT+WL/WT/WW : {'/'.join(str(count) for count in penta)}")


if __name__ == "__main__":
    main()
