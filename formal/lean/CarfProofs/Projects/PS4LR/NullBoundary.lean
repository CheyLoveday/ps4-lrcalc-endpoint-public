import CarfProofs.Projects.PS4LR.Definitions
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring

namespace CarfProofs.Projects.PS4LR

theorem plug_minus_pi_identity
    (N₁ a N n : Rat) (hN : N ≠ 0) (hNn : N - n ≠ 0) :
    p_plug N₁ a N n - π N₁ N = -(a - n * π N₁ N) / (N - n) := by
  unfold p_plug π
  field_simp [hN, hNn]
  ring

theorem expected_null_or_one
    (N₁ N₂ n : Rat)
    (hN : N₁ + N₂ ≠ 0)
    (hn : n ≠ 0)
    (hN₁ : N₁ ≠ 0)
    (hN₂ : N₂ ≠ 0)
    (hNn : N₁ + N₂ - n ≠ 0) :
    OR
        (n * (N₁ / (N₁ + N₂)))
        (n * (1 - N₁ / (N₁ + N₂)))
        (N₁ - n * (N₁ / (N₁ + N₂)))
        (N₂ - n * (1 - N₁ / (N₁ + N₂))) = 1 := by
  unfold OR
  field_simp [hN, hn, hN₁, hN₂, hNn]
  ring

end CarfProofs.Projects.PS4LR
