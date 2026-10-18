import CarfProofs.Projects.PS4LR.Definitions
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith

namespace CarfProofs.Projects.PS4LR

-- `hp` ensures `b = n * (1 - p) ≠ 0`; `hc` ensures `c = N₁ - n * p ≠ 0`.
theorem fixed_boundary_quadratic
    (x N₁ N₂ n p : Rat)
    (hn : n ≠ 0)
    (hp : 1 - p ≠ 0)
    (hc : N₁ - n * p ≠ 0) :
    OR
        (n * p)
        (n * (1 - p))
        (N₁ - n * p)
        (N₂ - n + n * p) = x ↔
      n * (x - 1) * p ^ 2 - (x * (N₁ + n) + N₂ - n) * p + x * N₁ = 0 := by
  constructor <;> intro h
  · unfold OR at h
    field_simp [hn, hp, hc] at h
    ring_nf at h
    linarith
  · unfold OR
    field_simp [hn, hp, hc]
    ring_nf
    linarith [h]

theorem quadratic_at_one_eq_pi
    (N₁ N₂ n p : Rat)
    (hN : N₁ + N₂ ≠ 0) :
    n * (((1 : Rat) - 1) * p ^ 2) - (((1 : Rat) * (N₁ + n) + N₂ - n) * p) + (1 : Rat) * N₁ = 0 ↔
      p = π N₁ (N₁ + N₂) := by
  constructor <;> intro h
  · ring_nf at h
    unfold π
    field_simp [hN]
    linarith
  · unfold π at h
    ring_nf
    field_simp [hN] at h
    linarith

end CarfProofs.Projects.PS4LR
