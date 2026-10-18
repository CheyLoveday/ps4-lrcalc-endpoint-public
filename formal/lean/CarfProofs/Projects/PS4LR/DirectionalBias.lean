import CarfProofs.Projects.PS4LR.Definitions
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith

namespace CarfProofs.Projects.PS4LR

theorem p_plug_x_difference_identity
    (x N₁ N₂ n a₁ a₂ : Rat)
    (hden₁ : x * (N₁ - a₁) + N₂ - n + a₁ ≠ 0)
    (hden₂ : x * (N₁ - a₂) + N₂ - n + a₂ ≠ 0) :
    p_plug_x x N₁ N₂ n a₂ - p_plug_x x N₁ N₂ n a₁ =
      x * (N₁ + N₂ - n) * (a₁ - a₂) /
        ((x * (N₁ - a₂) + N₂ - n + a₂) * (x * (N₁ - a₁) + N₂ - n + a₁)) := by
  unfold p_plug_x
  field_simp [hden₁, hden₂]
  ring

theorem p_plug_x_strict_antitone
    (x N₁ N₂ n a₁ a₂ : Rat)
    (hx : 0 < x)
    (hNn : 0 < N₁ + N₂ - n)
    (ha : a₁ < a₂)
    (hden₁ : 0 < x * (N₁ - a₁) + N₂ - n + a₁)
    (hden₂ : 0 < x * (N₁ - a₂) + N₂ - n + a₂) :
    p_plug_x x N₁ N₂ n a₂ < p_plug_x x N₁ N₂ n a₁ := by
  have hscale : 0 < x * (N₁ + N₂ - n) := by
    exact mul_pos hx hNn
  have hdelta : a₁ - a₂ < 0 := by
    exact sub_neg.mpr ha
  have hnum : x * (N₁ + N₂ - n) * (a₁ - a₂) < 0 := by
    exact mul_neg_of_pos_of_neg hscale hdelta
  have hfrac :
      x * (N₁ + N₂ - n) * (a₁ - a₂) /
          ((x * (N₁ - a₂) + N₂ - n + a₂) * (x * (N₁ - a₁) + N₂ - n + a₁)) < 0 := by
    rw [div_lt_iff₀ (mul_pos hden₂ hden₁)]
    simpa using hnum
  have hdiff :
      p_plug_x x N₁ N₂ n a₂ - p_plug_x x N₁ N₂ n a₁ < 0 := by
    rw [p_plug_x_difference_identity x N₁ N₂ n a₁ a₂ (ne_of_gt hden₁) (ne_of_gt hden₂)]
    exact hfrac
  linarith

end CarfProofs.Projects.PS4LR
