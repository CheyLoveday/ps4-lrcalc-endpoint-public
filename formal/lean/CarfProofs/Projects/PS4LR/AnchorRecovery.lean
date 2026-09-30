/-
  Anchor equality for the implemented target cutoff.

  The manuscript states that the implemented target cutoff p_impl(x),
  which contains the observed case-carrier count a, equals its fixed
  counterpart q_x exactly when a sits at the expected-allocation anchor
  a = n·q_x. This file machine-checks both directions:

  1. `p_plug_xR_cast` embeds the ℚ definition `p_plug_x` into ℝ, so the
     real-valued cutoff studied here is compiled-provably the same
     formula the displacement identities are proved about.
  2. `anchor_recovery`: substituting a = n·q at a root q of Q recovers
     p_impl(x) = q.
  3. `anchor_uniqueness`: conversely, p_impl(x) = q forces a = n·q; the
     factorisation (n·q - a)·(x·(1 - q) + q) = 0 does the work, and
     x·(1 - q) + q > 0 for x > 0 and q ∈ (0, 1).
  4. `anchor_iff` packages the biconditional.
-/
import CarfProofs.Projects.PS4LR.FixedBoundaryReal
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Linarith

namespace CarfProofs.Projects.PS4LR

/-- Real-valued implemented target cutoff p_impl(x) as a function of the
observed case-carrier count a (same formula as `p_plug_x`). -/
noncomputable def p_plug_xR (x N₁ N₂ n a : ℝ) : ℝ :=
  x * (N₁ - a) / (x * (N₁ - a) + N₂ - n + a)

/-- The ℚ implemented-cutoff definition embeds into the ℝ one: both
fields evaluate the same formula. -/
theorem p_plug_xR_cast (x N₁ N₂ n a : ℚ) :
    ((p_plug_x x N₁ N₂ n a : ℚ) : ℝ) =
      p_plug_xR (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) (n : ℝ) (a : ℝ) := by
  unfold p_plug_x p_plug_xR
  push_cast
  rfl

/-- **Anchor recovery.** At a root q of Q in (0, 1), substituting the
expected-allocation anchor a = n·q into the implemented target cutoff
recovers q exactly. -/
theorem anchor_recovery (x N₁ N₂ n q : ℝ)
    (hx : 0 < x)
    (_hn : 0 < n)
    (hcar : 0 < N₁ + N₂ - n)
    (hq_mem : q ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ q = 0) :
    p_plug_xR x N₁ N₂ n (n * q) = q := by
  obtain ⟨hc, hd⟩ := root_cells_pos n x N₁ N₂ q hx hcar hq_mem hroot
  obtain ⟨hq0, hq1⟩ := hq_mem
  have hkey : x * (N₁ - n * q) * (1 - q) = q * (N₂ - n + n * q) := by
    have h := Q_eq_cell_form n x N₁ N₂ q
    rw [hroot] at h
    linarith
  have hden : 0 < x * (N₁ - n * q) + N₂ - n + n * q := by
    have : 0 < x * (N₁ - n * q) := mul_pos hx hc
    nlinarith
  unfold p_plug_xR
  rw [div_eq_iff (ne_of_gt hden)]
  linear_combination hkey

/-- **Anchor uniqueness.** If the implemented target cutoff equals a
root q of Q in (0, 1), the observed count a must sit at the expected
anchor n·q. The proof factors the difference of the two cutoff
equations as (n·q - a)·(x·(1 - q) + q) = 0 and notes the second factor
is strictly positive. -/
theorem anchor_uniqueness (x N₁ N₂ n a q : ℝ)
    (hx : 0 < x)
    (hq_mem : q ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ q = 0)
    (hden : x * (N₁ - a) + N₂ - n + a ≠ 0)
    (heq : p_plug_xR x N₁ N₂ n a = q) :
    a = n * q := by
  obtain ⟨hq0, hq1⟩ := hq_mem
  have hkey : x * (N₁ - n * q) * (1 - q) = q * (N₂ - n + n * q) := by
    have h := Q_eq_cell_form n x N₁ N₂ q
    rw [hroot] at h
    linarith
  have heq' : x * (N₁ - a) = q * (x * (N₁ - a) + N₂ - n + a) := by
    unfold p_plug_xR at heq
    rw [div_eq_iff hden] at heq
    linarith
  have hfac : (n * q - a) * (x * (1 - q) + q) = 0 := by
    linear_combination heq' - hkey
  have hpos : 0 < x * (1 - q) + q := by nlinarith
  rcases mul_eq_zero.mp hfac with h0 | h0
  · linarith
  · exact absurd h0 (ne_of_gt hpos)

/-- Real-valued restatement of `p_plug_x_difference_identity`: the exact
closed-form difference of the implemented target cutoff between two
observed allocations. -/
theorem p_plug_xR_difference_identity
    (x N₁ N₂ n a₁ a₂ : ℝ)
    (hden₁ : x * (N₁ - a₁) + N₂ - n + a₁ ≠ 0)
    (hden₂ : x * (N₁ - a₂) + N₂ - n + a₂ ≠ 0) :
    p_plug_xR x N₁ N₂ n a₂ - p_plug_xR x N₁ N₂ n a₁ =
      x * (N₁ + N₂ - n) * (a₁ - a₂) /
        ((x * (N₁ - a₂) + N₂ - n + a₂) * (x * (N₁ - a₁) + N₂ - n + a₁)) := by
  unfold p_plug_xR
  field_simp [hden₁, hden₂]
  ring

/-- **General endpoint-displacement identity.** The displacement of the
implemented target cutoff from the fixed root q is exactly the scaled
distance of the observed count a from the expected anchor n·q. This is
the general-x closed form: for x = 1 it reduces to the lower-OR
displacement identity `plug_minus_pi_identity`. -/
theorem displacement_from_anchor (x N₁ N₂ n a q : ℝ)
    (hx : 0 < x)
    (hn : 0 < n)
    (hcar : 0 < N₁ + N₂ - n)
    (hq_mem : q ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ q = 0)
    (hden_a : x * (N₁ - a) + N₂ - n + a ≠ 0) :
    p_plug_xR x N₁ N₂ n a - q =
      x * (N₁ + N₂ - n) * (n * q - a) /
        ((x * (N₁ - a) + N₂ - n + a) *
          (x * (N₁ - n * q) + N₂ - n + n * q)) := by
  obtain ⟨hc, hd⟩ := root_cells_pos n x N₁ N₂ q hx hcar hq_mem hroot
  have hden_q : 0 < x * (N₁ - n * q) + N₂ - n + n * q := by
    have : 0 < x * (N₁ - n * q) := mul_pos hx hc
    nlinarith
  have hrec := anchor_recovery x N₁ N₂ n q hx hn hcar hq_mem hroot
  calc p_plug_xR x N₁ N₂ n a - q
      = p_plug_xR x N₁ N₂ n a - p_plug_xR x N₁ N₂ n (n * q) := by rw [hrec]
    _ = x * (N₁ + N₂ - n) * (n * q - a) /
          ((x * (N₁ - a) + N₂ - n + a) *
            (x * (N₁ - n * q) + N₂ - n + n * q)) :=
        p_plug_xR_difference_identity x N₁ N₂ n (n * q) a
          (ne_of_gt hden_q) hden_a

/-- **Anchor equality, packaged.** Under the root and noncarrier
hypotheses, the implemented target cutoff equals the fixed root q iff
the observed count sits at the expected anchor a = n·q. -/
theorem anchor_iff (x N₁ N₂ n a q : ℝ)
    (hx : 0 < x)
    (hn : 0 < n)
    (hcar : 0 < N₁ + N₂ - n)
    (hq_mem : q ∈ Set.Ioo (0 : ℝ) 1)
    (hroot : Q n x N₁ N₂ q = 0)
    (hden : x * (N₁ - a) + N₂ - n + a ≠ 0) :
    p_plug_xR x N₁ N₂ n a = q ↔ a = n * q := by
  constructor
  · exact anchor_uniqueness x N₁ N₂ n a q hx hq_mem hroot hden
  · intro ha
    subst ha
    exact anchor_recovery x N₁ N₂ n q hx hn hcar hq_mem hroot

end CarfProofs.Projects.PS4LR
