import Mathlib.Data.Nat.Choose.Sum
import Mathlib.Tactic

namespace CarfProofs.Projects.PS4LR

/-- Exact mass on the finite support {0,...,n}; no floating-point evaluation. -/
def binomialMass (n : ℕ) (p : ℝ) (k : ℕ) : ℝ :=
  p ^ k * (1 - p) ^ (n - k) * (n.choose k : ℝ)

theorem binomialMass_nonneg (n k : ℕ) (p : ℝ) (hp : 0 ≤ p) (hp1 : p ≤ 1) :
    0 ≤ binomialMass n p k := by
  unfold binomialMass
  exact mul_nonneg (mul_nonneg (pow_nonneg hp _) (pow_nonneg (sub_nonneg.mpr hp1) _))
    (Nat.cast_nonneg _)

theorem binomialMass_sum (n : ℕ) (p : ℝ) :
    (∑ k ∈ Finset.range (n + 1), binomialMass n p k) = 1 := by
  unfold binomialMass
  rw [← add_pow]
  have h : p + (1 - p) = 1 := by ring
  rw [h, one_pow]

end CarfProofs.Projects.PS4LR
