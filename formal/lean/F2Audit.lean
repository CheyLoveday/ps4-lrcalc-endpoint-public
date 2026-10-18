import CarfProofs.Projects.PS4LR.BetaBinomial

open CarfProofs.Projects.PS4LR

set_option format.width 10000

#print CarfProofs.Projects.PS4LR.betaKernel
#print CarfProofs.Projects.PS4LR.incompleteBeta
#print CarfProofs.Projects.PS4LR.regularizedIncompleteBeta
#print CarfProofs.Projects.PS4LR.betaBinomialSize
#print CarfProofs.Projects.PS4LR.betaBinomialUpperTail
#print CarfProofs.Projects.PS4LR.betaBinomialLowerTail
#check @CarfProofs.Projects.PS4LR.incompleteBeta_one_pos
#check @CarfProofs.Projects.PS4LR.regularizedIncompleteBeta_eq_upperTail
#check @CarfProofs.Projects.PS4LR.one_sub_regularizedIncompleteBeta_eq_lowerTail
#check @CarfProofs.Projects.PS4LR.posterior_regularizedIncompleteBeta_tails
#print axioms CarfProofs.Projects.PS4LR.betaBernstein_derivative
#print axioms CarfProofs.Projects.PS4LR.beta_sum_difference
#print axioms CarfProofs.Projects.PS4LR.betaTailPolynomial_derivative
#print axioms CarfProofs.Projects.PS4LR.betaTailPolynomial_eval
#print axioms CarfProofs.Projects.PS4LR.betaTailPolynomial_zero
#print axioms CarfProofs.Projects.PS4LR.betaTailPolynomial_one
#print axioms CarfProofs.Projects.PS4LR.betaDerivativeScale_pos
#print axioms CarfProofs.Projects.PS4LR.betaTail_hasDerivAt
#print axioms CarfProofs.Projects.PS4LR.betaTail_integral
#print axioms CarfProofs.Projects.PS4LR.betaTail_one
#print axioms CarfProofs.Projects.PS4LR.incompleteBeta_one_pos
#print axioms CarfProofs.Projects.PS4LR.regularizedIncompleteBeta_eq_upperTail
#print axioms CarfProofs.Projects.PS4LR.betaBinomial_tails_sum
#print axioms CarfProofs.Projects.PS4LR.one_sub_regularizedIncompleteBeta_eq_lowerTail
#print axioms CarfProofs.Projects.PS4LR.posterior_regularizedIncompleteBeta_tails

-- Exact locked propositions are independently elaborated as applications.

example
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β) :
    0 < incompleteBeta α β 1 :=
  CarfProofs.Projects.PS4LR.incompleteBeta_one_pos α β hα hβ

example
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β)
    (p : ℝ)
    (hp0 : 0 ≤ p)
    (hp1 : p ≤ 1) :
    regularizedIncompleteBeta α β p = betaBinomialUpperTail α β p :=
  CarfProofs.Projects.PS4LR.regularizedIncompleteBeta_eq_upperTail α β hα hβ p hp0 hp1

example
    (α β : ℕ)
    (hα : 1 ≤ α)
    (hβ : 1 ≤ β)
    (p : ℝ)
    (hp0 : 0 ≤ p)
    (hp1 : p ≤ 1) :
    1 - regularizedIncompleteBeta α β p = betaBinomialLowerTail α β p :=
  CarfProofs.Projects.PS4LR.one_sub_regularizedIncompleteBeta_eq_lowerTail α β hα hβ p hp0 hp1

example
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
        (Nat.choose (n + 1) k : ℝ) * p ^ k * (1 - p) ^ (n + 1 - k) :=
  CarfProofs.Projects.PS4LR.posterior_regularizedIncompleteBeta_tails a n ha p hp0 hp1

