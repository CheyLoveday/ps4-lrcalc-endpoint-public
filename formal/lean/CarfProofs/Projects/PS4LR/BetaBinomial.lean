import Mathlib.RingTheory.Polynomial.Bernstein
import Mathlib.Analysis.Calculus.Deriv.Polynomial
import Mathlib.MeasureTheory.Integral.IntervalIntegral.FundThmCalculus
import Mathlib.Algebra.BigOperators.Intervals
import Mathlib.Tactic

namespace CarfProofs.Projects.PS4LR

noncomputable def betaKernel (α β : ℕ) (t : ℝ) : ℝ :=
  t ^ (α - 1) * (1 - t) ^ (β - 1)

noncomputable def incompleteBeta (α β : ℕ) (p : ℝ) : ℝ :=
  ∫ t in (0 : ℝ)..p, betaKernel α β t

noncomputable def regularizedIncompleteBeta (α β : ℕ) (p : ℝ) : ℝ :=
  incompleteBeta α β p / incompleteBeta α β 1

def betaBinomialSize (α β : ℕ) : ℕ :=
  α + β - 1

def betaBinomialUpperTail (α β : ℕ) (p : ℝ) : ℝ :=
  ∑ k ∈ Finset.Icc α (betaBinomialSize α β),
    (Nat.choose (betaBinomialSize α β) k : ℝ) * p ^ k *
      (1 - p) ^ (betaBinomialSize α β - k)

def betaBinomialLowerTail (α β : ℕ) (p : ℝ) : ℝ :=
  ∑ k ∈ Finset.Icc 0 (α - 1),
    (Nat.choose (betaBinomialSize α β) k : ℝ) * p ^ k *
      (1 - p) ^ (betaBinomialSize α β - k)

/-- Polynomial representative, used only to apply the pinned Bernstein API. -/
noncomputable def betaTailPolynomial (n a : ℕ) : Polynomial ℝ :=
  ∑ k ∈ Finset.Icc a n, bernsteinPolynomial ℝ n k

/-- Compatibility with the exact pinned Bernstein derivative theorem; the index
is positive, so no negative exponent or fictitious boundary term is used. -/
theorem betaBernstein_derivative (n k : ℕ) (hk : 1 ≤ k) :
    (bernsteinPolynomial ℝ n k).derivative =
      (n : Polynomial ℝ) *
        (bernsteinPolynomial ℝ (n - 1) (k - 1) - bernsteinPolynomial ℝ (n - 1) k) := by
  convert bernsteinPolynomial.derivative_succ ℝ n (k - 1) using 1 <;>
    rw [Nat.sub_add_cancel hk]

/-- Finite telescoping including the terminal index. -/
theorem beta_sum_difference (f : ℕ → Polynomial ℝ) (n a : ℕ)
    (ha : 1 ≤ a) (han : a ≤ n) :
    (∑ k ∈ Finset.Icc a n, (f (k - 1) - f k)) = f (a - 1) - f n := by
  induction n with
  | zero => omega
  | succ n ih =>
    by_cases h : a ≤ n
    · rw [Finset.sum_Icc_succ_top (by omega), ih h]
      simp only [Nat.add_sub_cancel]
      abel
    · have : a = n + 1 := by omega
      subst a
      simp

theorem betaTailPolynomial_derivative (n a : ℕ) (ha : 1 ≤ a) (han : a ≤ n) :
    (betaTailPolynomial n a).derivative =
      (n : Polynomial ℝ) * bernsteinPolynomial ℝ (n - 1) (a - 1) := by
  unfold betaTailPolynomial
  rw [Polynomial.derivative_sum]
  calc
    _ = ∑ k ∈ Finset.Icc a n, (n : Polynomial ℝ) *
          (bernsteinPolynomial ℝ (n - 1) (k - 1) - bernsteinPolynomial ℝ (n - 1) k) := by
      apply Finset.sum_congr rfl
      intro k hk
      exact betaBernstein_derivative n k (le_trans ha (Finset.mem_Icc.mp hk).1)
    _ = (n : Polynomial ℝ) * (bernsteinPolynomial ℝ (n - 1) (a - 1) -
          bernsteinPolynomial ℝ (n - 1) n) := by
      rw [← Finset.mul_sum, beta_sum_difference _ n a ha han]
    _ = _ := by
      rw [bernsteinPolynomial.eq_zero_of_lt ℝ (by omega : n - 1 < n), sub_zero]

theorem betaTailPolynomial_eval (α β : ℕ) (p : ℝ) :
    (betaTailPolynomial (betaBinomialSize α β) α).eval p = betaBinomialUpperTail α β p := by
  simp [betaTailPolynomial, betaBinomialUpperTail, Polynomial.eval_finset_sum, bernsteinPolynomial]

theorem betaTailPolynomial_zero (n a : ℕ) (ha : 1 ≤ a) :
    (betaTailPolynomial n a).eval 0 = 0 := by
  simp only [betaTailPolynomial, Polynomial.eval_finset_sum]
  apply Finset.sum_eq_zero
  intro k hk
  rw [bernsteinPolynomial.eval_at_0]
  simp [show k ≠ 0 by have := (Finset.mem_Icc.mp hk).1; omega]

theorem betaTailPolynomial_one (n a : ℕ) (han : a ≤ n) :
    (betaTailPolynomial n a).eval 1 = 1 := by
  simp [betaTailPolynomial, Polynomial.eval_finset_sum, bernsteinPolynomial.eval_at_1, han]

/-- The positive scaling constant in the Bernstein derivative telescope. -/
noncomputable def betaDerivativeScale (α β : ℕ) : ℝ :=
  (betaBinomialSize α β : ℝ) * (Nat.choose (betaBinomialSize α β - 1) (α - 1) : ℝ)

theorem betaDerivativeScale_pos (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) :
    0 < betaDerivativeScale α β := by
  have hm : 1 ≤ betaBinomialSize α β := by unfold betaBinomialSize; omega
  have ha : α - 1 ≤ betaBinomialSize α β - 1 := by unfold betaBinomialSize; omega
  exact mul_pos (by exact_mod_cast (show 0 < betaBinomialSize α β by omega))
    (by exact_mod_cast Nat.choose_pos ha)

theorem betaTail_hasDerivAt (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) (p : ℝ) :
    HasDerivAt (fun t => (betaTailPolynomial (betaBinomialSize α β) α).eval t)
      (betaDerivativeScale α β * betaKernel α β p) p := by
  have ha : α ≤ betaBinomialSize α β := by unfold betaBinomialSize; omega
  have he : betaBinomialSize α β - 1 - (α - 1) = β - 1 := by unfold betaBinomialSize; omega
  convert (betaTailPolynomial (betaBinomialSize α β) α).hasDerivAt p using 1
  rw [betaTailPolynomial_derivative _ _ hα ha]
  simp only [Polynomial.eval_mul, Polynomial.eval_natCast, bernsteinPolynomial,
    Polynomial.eval_pow, Polynomial.eval_sub, Polynomial.eval_one, Polynomial.eval_X, he]
  unfold betaDerivativeScale betaKernel
  ring

theorem betaTail_integral (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) (p : ℝ) :
    betaBinomialUpperTail α β p = betaDerivativeScale α β * incompleteBeta α β p := by
  have hc : Continuous (fun t => betaDerivativeScale α β * betaKernel α β t) := by
    unfold betaKernel
    fun_prop
  have hi := intervalIntegral.integral_eq_sub_of_hasDerivAt
    (fun t _ => betaTail_hasDerivAt α β hα hβ t) (hc.intervalIntegrable 0 p)
  rw [betaTailPolynomial_zero _ _ hα, sub_zero, betaTailPolynomial_eval,
    intervalIntegral.integral_const_mul] at hi
  exact hi.symm

theorem betaTail_one (α β : ℕ) (hβ : 1 ≤ β) : betaBinomialUpperTail α β 1 = 1 := by
  rw [← betaTailPolynomial_eval, betaTailPolynomial_one]
  unfold betaBinomialSize
  omega

theorem incompleteBeta_one_pos
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β) :
    0 < incompleteBeta α β 1 := by
  have hi := betaTail_integral α β hα hβ 1
  rw [betaTail_one α β hβ] at hi
  exact (mul_pos_iff_of_pos_left (betaDerivativeScale_pos α β hα hβ)).mp (by linarith)

-- The locked domain hypotheses are retained although the polynomial/FTC
-- argument establishes the identity for every real endpoint.
set_option linter.unusedVariables false in
theorem regularizedIncompleteBeta_eq_upperTail
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β)
    (p : ℝ)
    (hp0 : 0 ≤ p)
    (hp1 : p ≤ 1) :
    regularizedIncompleteBeta α β p = betaBinomialUpperTail α β p := by
  clear hp0 hp1
  have hi := betaTail_integral α β hα hβ 1
  rw [betaTail_one α β hβ] at hi
  rw [regularizedIncompleteBeta, betaTail_integral α β hα hβ p]
  apply (div_eq_iff (ne_of_gt (incompleteBeta_one_pos α β hα hβ))).mpr
  calc
    incompleteBeta α β p = incompleteBeta α β p *
        (betaDerivativeScale α β * incompleteBeta α β 1) := by rw [← hi, mul_one]
    _ = _ := by ring

theorem betaBinomial_tails_sum (α β : ℕ) (hα : 1 ≤ α) (hβ : 1 ≤ β) (p : ℝ) :
    betaBinomialLowerTail α β p + betaBinomialUpperTail α β p = 1 := by
  let n := betaBinomialSize α β
  let f := fun k => (bernsteinPolynomial ℝ n k).eval p
  have ha : α ≤ n + 1 := by dsimp [n, betaBinomialSize]; omega
  have hlo : Finset.Icc 0 (α - 1) = Finset.Ico 0 α := by
    ext k
    simp only [Finset.mem_Icc, Finset.mem_Ico]
    omega
  have hs := Finset.sum_Ico_consecutive f (Nat.zero_le α) ha
  have ht := congrArg (fun P : Polynomial ℝ => P.eval p) (bernsteinPolynomial.sum ℝ n)
  dsimp only at ht
  rw [Polynomial.eval_finset_sum, Polynomial.eval_one] at ht
  have hv : betaBinomialLowerTail α β p + betaBinomialUpperTail α β p =
      ∑ k ∈ Finset.range (n + 1), f k := by
    simpa [betaBinomialLowerTail, betaBinomialUpperTail, hlo,
      ← Finset.Ico_add_one_right_eq_Icc, Nat.Ico_zero_eq_range,
      f, n, bernsteinPolynomial] using hs
  exact hv.trans ht

theorem one_sub_regularizedIncompleteBeta_eq_lowerTail
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β)
    (p : ℝ)
    (hp0 : 0 ≤ p)
    (hp1 : p ≤ 1) :
    1 - regularizedIncompleteBeta α β p = betaBinomialLowerTail α β p := by
  rw [regularizedIncompleteBeta_eq_upperTail α β hα hβ p hp0 hp1]
  have := betaBinomial_tails_sum α β hα hβ p
  linarith

theorem posterior_regularizedIncompleteBeta_tails
    (a n : ℕ)
    (ha : a ≤ n)
    (p : ℝ)
    (hp0 : 0 ≤ p)
    (hp1 : p ≤ 1) :
    regularizedIncompleteBeta (a + 1) (n - a + 1) p =
      ∑ k ∈ Finset.Icc (a + 1) (n + 1),
        (Nat.choose (n + 1) k : ℝ) * p ^ k * (1 - p) ^ (n + 1 - k) ∧
    1 - regularizedIncompleteBeta (a + 1) (n - a + 1) p =
      ∑ k ∈ Finset.Icc 0 a,
        (Nat.choose (n + 1) k : ℝ) * p ^ k * (1 - p) ^ (n + 1 - k) := by
  have hm : betaBinomialSize (a + 1) (n - a + 1) = n + 1 := by
    unfold betaBinomialSize
    omega
  constructor
  · simpa only [betaBinomialUpperTail, hm] using
      regularizedIncompleteBeta_eq_upperTail (a + 1) (n - a + 1)
        (by omega) (by omega) p hp0 hp1
  · simpa only [betaBinomialLowerTail, hm, Nat.add_sub_cancel] using
      one_sub_regularizedIncompleteBeta_eq_lowerTail (a + 1) (n - a + 1)
        (by omega) (by omega) p hp0 hp1

end CarfProofs.Projects.PS4LR
