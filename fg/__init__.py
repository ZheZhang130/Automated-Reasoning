"""CSC2108 overnight exploration of Conditions F (contract-guided verification) and G (feedback-conditioned replanning).

Both conditions start from the frozen official C (`plan-v1`) artifacts and the frozen `frozen-v6` local agent. Hooks are
dormant until their trigger fires, so every arm is byte-identical to C before its trigger (checked by candidate hashes).
"""
