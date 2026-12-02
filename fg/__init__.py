"""CSC2108 overnight exploration of Conditions F (contract-guided verification) and G (feedback-conditioned replanning).

Both conditions start from the frozen official C (`plan-v1`) artifacts and the frozen `frozen-v6` local agent. Hooks are
dormant until their trigger fires, so every arm shares its pre-trigger trajectory with live host C (checked per run).
Modules are imported lazily (``fg.f_verify``, ``fg.g_replan``) so an F or G defect can never break a C run.
"""
