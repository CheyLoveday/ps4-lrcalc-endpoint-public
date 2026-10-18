/-
  Root existence and uniqueness for the fixed-boundary quadratic.

  The quadratic from `fixed_boundary_quadratic`:
    Q(p) = n(x-1)p² - [x(N₁+n) + N₂-n]p + xN₁

  We prove:
  1. Q(0) = xN₁ > 0
  2. Q(1) = -N₂ < 0
  3. By the intermediate value theorem, there exists p ∈ (0, 1) with Q(p) = 0.
  4. Since the leading coefficient n(x-1) > 0 (parabola opens upward),
     there is exactly one root in (0, 1) and it is the smaller root.

  These results work over ℝ. The algebraic identity `fixed_boundary_quadratic`
  (proven over ℚ) transfers to ℝ by the embedding ℚ ↪ ℝ; the root existence
  claim requires the completeness of ℝ (IVT).
-/
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Polyrith
import Mathlib.Tactic.Ring
import Mathlib.Topology.Order.IntermediateValue
import Mathlib.Topology.ContinuousOn

namespace CarfProofs.Projects.PS4LR

/-- The fixed-boundary quadratic evaluated at a point. -/
noncomputable def Q (n x N₁ N₂ p : ℝ) : ℝ :=
  n * (x - 1) * p ^ 2 - (x * (N₁ + n) + N₂ - n) * p + x * N₁

/-- Q(0) = x * N₁. -/
theorem Q_at_zero (n x N₁ N₂ : ℝ) :
    Q n x N₁ N₂ 0 = x * N₁ := by
  unfold Q; ring

/-- Q(1) = -N₂. -/
theorem Q_at_one (n x N₁ N₂ : ℝ) :
    Q n x N₁ N₂ 1 = -N₂ := by
  unfold Q; ring

/-- Q(0) > 0 under the standard positivity conditions. -/
theorem Q_zero_pos (n x N₁ N₂ : ℝ)
    (hx : 0 < x) (hN₁ : 0 < N₁) :
    0 < Q n x N₁ N₂ 0 := by
  rw [Q_at_zero]
  exact mul_pos hx hN₁

/-- Q(1) < 0 under the standard positivity conditions. -/
theorem Q_one_neg (n x N₁ N₂ : ℝ)
    (hN₂ : 0 < N₂) :
    Q n x N₁ N₂ 1 < 0 := by
  rw [Q_at_one]
  linarith

/-- Q is continuous (it is a polynomial). -/
theorem Q_continuous (n x N₁ N₂ : ℝ) :
    Continuous (Q n x N₁ N₂) := by
  unfold Q
  fun_prop

/-- **Root existence.** Under the standard positivity conditions
(x > 0, N₁ > 0, N₂ > 0), there exists p ∈ Set.Ioo 0 1 such that
Q(p) = 0. This follows from the intermediate value theorem applied
to Q(0) > 0 and Q(1) < 0. -/
theorem root_exists_in_unit_interval (n x N₁ N₂ : ℝ)
    (hx : 0 < x) (hN₁ : 0 < N₁) (hN₂ : 0 < N₂) :
    ∃ p ∈ Set.Ioo 0 1, Q n x N₁ N₂ p = 0 := by
  have hQ0 : 0 < Q n x N₁ N₂ 0 := Q_zero_pos n x N₁ N₂ hx hN₁
  have hQ1 : Q n x N₁ N₂ 1 < 0 := Q_one_neg n x N₁ N₂ hN₂
  have hcont : ContinuousOn (Q n x N₁ N₂) (Set.Icc 0 1) :=
    (Q_continuous n x N₁ N₂).continuousOn
  have h01 : (0 : ℝ) ≤ 1 := by norm_num
  have hzero_mem : (0 : ℝ) ∈ Set.Icc (Q n x N₁ N₂ 1) (Q n x N₁ N₂ 0) :=
    ⟨le_of_lt hQ1, le_of_lt hQ0⟩
  rcases (intermediate_value_Icc' h01 hcont) hzero_mem with ⟨p, hp, hp_zero⟩
  have hp_ne_zero : p ≠ 0 := by
    intro hp0
    subst p
    linarith
  have hp_ne_one : p ≠ 1 := by
    intro hp1
    subst p
    linarith
  exact
    ⟨p,
      ⟨lt_of_le_of_ne hp.1 (Ne.symm hp_ne_zero), lt_of_le_of_ne hp.2 hp_ne_one⟩,
      hp_zero⟩

/-- The leading coefficient is positive when x > 1 and n > 0. -/
theorem leading_coeff_pos (n x : ℝ)
    (hx : 1 < x) (hn : 0 < n) :
    0 < n * (x - 1) := by
  exact mul_pos hn (sub_pos.mpr hx)

/-- **Uniqueness in (0, 1).** When the leading coefficient n(x-1) > 0,
the parabola opens upward. Combined with Q(0) > 0, this means the
quadratic can cross zero at most once in (0, 1): it goes from positive
at p = 0 to negative at the root, and the upward-opening shape ensures
it does not return to zero before p = 1.

Formally: if p₁ and p₂ are both roots in [0, 1], then p₁ = p₂. -/
theorem root_unique_in_unit_interval (n x N₁ N₂ : ℝ)
    (hx : 1 < x) (hn : 0 < n) (_hN₁ : 0 < N₁) (hN₂ : 0 < N₂)
    (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo 0 1) (hp₂_mem : p₂ ∈ Set.Ioo 0 1)
    (hp₁_root : Q n x N₁ N₂ p₁ = 0) (hp₂_root : Q n x N₁ N₂ p₂ = 0) :
    p₁ = p₂ := by
  -- Both roots satisfy the quadratic, so their difference factors as
  -- n(x-1)(p₁ - p₂)(p₁ + p₂) - [x(N₁+n) + N₂ - n](p₁ - p₂) = 0
  -- i.e. (p₁ - p₂) * [n(x-1)(p₁ + p₂) - (x(N₁+n) + N₂ - n)] = 0
  -- So either p₁ = p₂ or p₁ + p₂ = [x(N₁+n) + N₂ - n] / [n(x-1)]
  -- The second case: by Vieta, p₁ + p₂ = -b/a and p₁*p₂ = c/a = xN₁/[n(x-1)]
  -- If both roots are in (0,1), then p₁ + p₂ < 2, and p₁*p₂ > 0.
  -- But p₁*p₂ = xN₁/[n(x-1)] and p₁ + p₂ = [x(N₁+n)+N₂-n]/[n(x-1)]
  -- We need to show these are inconsistent with both in (0,1).
  -- Since Q(0) > 0 and Q(1) < 0 and the parabola opens upward,
  -- one root is in (0,1) and the other is in (1, ∞).
  -- Proof: if both p₁, p₂ ∈ (0,1), then p₁*p₂ < 1.
  -- But p₁*p₂ = xN₁/[n(x-1)]. We also have Q(1) = -N₂ < 0.
  -- Since the parabola opens upward with Q(1) < 0, the value 1 lies
  -- strictly between the two roots. So they can't both be < 1.
  have ha_pos : 0 < n * (x - 1) := leading_coeff_pos n x hx hn
  -- Q(p) = n(x-1) * (p - p₁)(p - p₂) when both are roots
  -- Q(1) = n(x-1) * (1 - p₁)(1 - p₂) = -N₂ < 0
  -- Since n(x-1) > 0, we need (1 - p₁)(1 - p₂) < 0
  -- Both p₁, p₂ ∈ (0,1) means 0 < 1 - p₁ and 0 < 1 - p₂
  -- So (1 - p₁)(1 - p₂) > 0, contradiction.
  have hp₁_lt : 0 < 1 - p₁ := by linarith [hp₁_mem.2]
  have hp₂_lt : 0 < 1 - p₂ := by linarith [hp₂_mem.2]
  -- Q(1) expressed via factored form
  have hdiff : Q n x N₁ N₂ p₁ - Q n x N₁ N₂ p₂ = 0 := by
    rw [hp₁_root, hp₂_root]; ring
  -- Expand: n(x-1)(p₁² - p₂²) - [x(N₁+n)+N₂-n](p₁ - p₂) = 0
  -- = (p₁ - p₂) * [n(x-1)(p₁ + p₂) - (x(N₁+n)+N₂-n)] = 0
  have hexpand : (p₁ - p₂) * (n * (x - 1) * (p₁ + p₂) -
      (x * (N₁ + n) + N₂ - n)) = 0 := by
    have : Q n x N₁ N₂ p₁ - Q n x N₁ N₂ p₂ =
        (p₁ - p₂) * (n * (x - 1) * (p₁ + p₂) - (x * (N₁ + n) + N₂ - n)) := by
      unfold Q; ring
    linarith [hdiff]
  -- Case split: either p₁ = p₂ or the bracket is zero
  rcases mul_eq_zero.mp hexpand with heq | hbracket
  · linarith
  · -- If the bracket is zero, then p₁ + p₂ = [x(N₁+n)+N₂-n] / [n(x-1)]
    -- We derive a contradiction: both in (0,1) would require Q(1) ≥ 0.
    -- From Q(p₁) = 0 we get: x*N₁ = (x*(N₁+n)+N₂-n)*p₁ - n*(x-1)*p₁²
    -- = p₁ * [(x*(N₁+n)+N₂-n) - n*(x-1)*p₁]
    -- And we know Q(1) = -N₂ < 0.
    -- Use: Q(1) = n(x-1)*1 - (x*(N₁+n)+N₂-n)*1 + x*N₁
    --           = n(x-1) + x*N₁ - x*(N₁+n) - N₂ + n = -N₂
    -- Now from hbracket: n*(x-1)*(p₁+p₂) = x*(N₁+n)+N₂-n
    -- And from hp₁_root: n*(x-1)*p₁² - (x*(N₁+n)+N₂-n)*p₁ + x*N₁ = 0
    -- Substitute: n*(x-1)*p₁² - n*(x-1)*(p₁+p₂)*p₁ + x*N₁ = 0
    --           = n*(x-1)*p₁*(p₁ - p₁ - p₂) + x*N₁ = 0
    --           = -n*(x-1)*p₁*p₂ + x*N₁ = 0
    -- So p₁*p₂ = x*N₁ / [n*(x-1)]
    have hprod : n * (x - 1) * p₁ * p₂ = x * N₁ := by
      have hq := hp₁_root
      unfold Q at hq
      -- From hbracket: x*(N₁+n)+N₂-n = n*(x-1)*(p₁+p₂)
      have hsub : x * (N₁ + n) + N₂ - n = n * (x - 1) * (p₁ + p₂) := by linarith
      nlinarith [hsub, hq]
    -- Now: Q(1) = n*(x-1)*(1-p₁)*(1-p₂)
    --           = n*(x-1)*(1 - (p₁+p₂) + p₁*p₂)
    -- Substitute p₁+p₂ and p₁*p₂:
    -- = n*(x-1) - n*(x-1)*(p₁+p₂) + n*(x-1)*p₁*p₂
    -- = n*(x-1) - (x*(N₁+n)+N₂-n) + x*N₁
    -- = -N₂  ✓
    -- And Q(1) = n*(x-1)*(1-p₁)*(1-p₂) = -N₂ < 0
    -- But n*(x-1) > 0, (1-p₁) > 0, (1-p₂) > 0
    -- so the product is > 0, contradiction.
    have hQ1 : Q n x N₁ N₂ 1 = n * (x - 1) * ((1 - p₁) * (1 - p₂)) := by
      unfold Q
      have hsub : x * (N₁ + n) + N₂ - n = n * (x - 1) * (p₁ + p₂) := by linarith
      nlinarith [hsub, hprod]
    have hQ1_neg : Q n x N₁ N₂ 1 < 0 := Q_one_neg n x N₁ N₂ hN₂
    have hprod_pos : 0 < (1 - p₁) * (1 - p₂) := mul_pos hp₁_lt hp₂_lt
    have hcontrad : 0 < Q n x N₁ N₂ 1 := by
      rw [hQ1]
      exact mul_pos ha_pos hprod_pos
    linarith

/-- Distinct roots satisfy the Vieta product identity without dividing by the
leading coefficient. -/
theorem distinct_roots_product (n x N₁ N₂ p₁ p₂ : ℝ)
    (hp₁_root : Q n x N₁ N₂ p₁ = 0)
    (hp₂_root : Q n x N₁ N₂ p₂ = 0)
    (hne : p₁ ≠ p₂) :
    n * (x - 1) * p₁ * p₂ = x * N₁ := by
  have hdiff : Q n x N₁ N₂ p₁ - Q n x N₁ N₂ p₂ = 0 := by
    rw [hp₁_root, hp₂_root]
    ring
  have hfactor :
      (p₁ - p₂) *
          (n * (x - 1) * (p₁ + p₂) - (x * (N₁ + n) + N₂ - n)) =
        0 := by
    have :
        Q n x N₁ N₂ p₁ - Q n x N₁ N₂ p₂ =
          (p₁ - p₂) *
            (n * (x - 1) * (p₁ + p₂) - (x * (N₁ + n) + N₂ - n)) := by
      unfold Q
      ring
    linarith
  have hsum :
      n * (x - 1) * (p₁ + p₂) - (x * (N₁ + n) + N₂ - n) = 0 :=
    (mul_eq_zero.mp hfactor).resolve_left (sub_ne_zero.mpr hne)
  have hq := hp₁_root
  unfold Q at hq
  have hsum_mul :
      (n * (x - 1) * (p₁ + p₂) - (x * (N₁ + n) + N₂ - n)) * p₁ = 0 := by
    rw [hsum]
    ring
  nlinarith [hsum_mul]

/-- **A distinct second root lies above one.** Under the standard positive
study assumptions, a root in `(0, 1)` is the only admissible probability root.
Any distinct real root of the same quadratic is strictly greater than one. -/
theorem root_other_gt_one (n x N₁ N₂ : ℝ)
    (hx : 1 < x) (hn : 0 < n) (hN₁ : 0 < N₁) (hN₂ : 0 < N₂)
    (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo 0 1)
    (hp₁_root : Q n x N₁ N₂ p₁ = 0)
    (hp₂_root : Q n x N₁ N₂ p₂ = 0)
    (hne : p₁ ≠ p₂) :
    1 < p₂ := by
  have ha_pos : 0 < n * (x - 1) := leading_coeff_pos n x hx hn
  have hx_pos : 0 < x := lt_trans (by norm_num) hx
  have hrhs_pos : 0 < x * N₁ := mul_pos hx_pos hN₁
  have hprod :
      n * (x - 1) * p₁ * p₂ = x * N₁ :=
    distinct_roots_product n x N₁ N₂ p₁ p₂ hp₁_root hp₂_root hne
  have hp₂_pos : 0 < p₂ := by
    by_contra hp₂_not_pos
    have hp₂_nonpos : p₂ ≤ 0 := le_of_not_gt hp₂_not_pos
    have hleft_nonpos : n * (x - 1) * p₁ * p₂ ≤ 0 :=
      mul_nonpos_of_nonneg_of_nonpos
        (le_of_lt (mul_pos ha_pos hp₁_mem.1))
        hp₂_nonpos
    linarith
  have hp₂_not_lt_one : ¬p₂ < 1 := by
    intro hp₂_lt
    have hp₂_mem : p₂ ∈ Set.Ioo 0 1 := ⟨hp₂_pos, hp₂_lt⟩
    have heq :
        p₁ = p₂ :=
      root_unique_in_unit_interval n x N₁ N₂ hx hn hN₁ hN₂
        p₁ p₂ hp₁_mem hp₂_mem hp₁_root hp₂_root
    exact hne heq
  have hp₂_ne_one : p₂ ≠ 1 := by
    intro hp₂_one
    have hroot_at_one : Q n x N₁ N₂ 1 = 0 := by
      simpa [hp₂_one] using hp₂_root
    have hQ1_neg : Q n x N₁ N₂ 1 < 0 := Q_one_neg n x N₁ N₂ hN₂
    linarith
  exact lt_of_le_of_ne (le_of_not_gt hp₂_not_lt_one) (Ne.symm hp₂_ne_one)

/-- **The root in `(0, 1)` is the smaller root.** A distinct second root is
strictly greater than one, so the admissible probability root is smaller. -/
theorem root_in_unit_is_smaller (n x N₁ N₂ : ℝ)
    (hx : 1 < x) (hn : 0 < n) (hN₁ : 0 < N₁) (hN₂ : 0 < N₂)
    (p₁ p₂ : ℝ)
    (hp₁_mem : p₁ ∈ Set.Ioo 0 1)
    (hp₁_root : Q n x N₁ N₂ p₁ = 0)
    (hp₂_root : Q n x N₁ N₂ p₂ = 0)
    (hne : p₁ ≠ p₂) :
    p₁ < p₂ := by
  exact
    lt_trans hp₁_mem.2
      (root_other_gt_one n x N₁ N₂ hx hn hN₁ hN₂
        p₁ p₂ hp₁_mem hp₁_root hp₂_root hne)

end CarfProofs.Projects.PS4LR
