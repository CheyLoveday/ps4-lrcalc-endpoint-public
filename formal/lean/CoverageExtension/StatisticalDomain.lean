import CarfProofs.Projects.PS4LR.FixedBoundaryReal
import CarfProofs.Projects.PS4LR.AnchorRecovery
import CoverageExtension.IntegratedScore

namespace CarfProofs.Projects.PS4LR

/-- Natural observed cells imply the positivity conditions of root assurance.
No inference about the sampling design is made. -/
theorem count_table_domain (a b c d : ℕ)
    (hcase : 0 < a + c) (hcontrol : 0 < b + d)
    (hcarrier : 0 < a + b) (hnoncarrier : 0 < c + d) :
    0 < ((a + c : ℕ) : ℝ) ∧ 0 < ((b + d : ℕ) : ℝ) ∧
    0 < ((a + b : ℕ) : ℝ) ∧
    0 < ((a + c : ℕ) : ℝ) + ((b + d : ℕ) : ℝ) - ((a + b : ℕ) : ℝ) := by
  constructor
  · exact_mod_cast hcase
  constructor
  · exact_mod_cast hcontrol
  constructor
  · exact_mod_cast hcarrier
  · push_cast
    have h : (0 : ℝ) < (c : ℝ) + (d : ℝ) := by exact_mod_cast hnoncarrier
    linarith

theorem count_pi_interior (a b c d : ℕ)
    (hcase : 0 < a + c) (hcontrol : 0 < b + d) :
    ((a + c : ℕ) : ℝ) / (((a + c : ℕ) : ℝ) + ((b + d : ℕ) : ℝ)) ∈
      Set.Ioo (0 : ℝ) 1 := by
  have h1 : (0 : ℝ) < ((a + c : ℕ) : ℝ) := by exact_mod_cast hcase
  have h2 : (0 : ℝ) < ((b + d : ℕ) : ℝ) := by exact_mod_cast hcontrol
  have ht := add_pos h1 h2
  exact ⟨div_pos h1 ht, (div_lt_one ht).mpr (by linarith)⟩

/-- A valid table instantiates the existing unique-root / OR theorem. -/
theorem count_fixed_root (a b c d : ℕ) (x : ℝ) (hx : 1 < x)
    (hcase : 0 < a + c) (hcontrol : 0 < b + d)
    (hcarrier : 0 < a + b) (hnoncarrier : 0 < c + d) :
    ∃ q ∈ Set.Ioo (0 : ℝ) 1,
      Q ((a + b : ℕ) : ℝ) x ((a + c : ℕ) : ℝ) ((b + d : ℕ) : ℝ) q = 0 ∧
      (∀ r ∈ Set.Ioo (0 : ℝ) 1,
        Q ((a + b : ℕ) : ℝ) x ((a + c : ℕ) : ℝ) ((b + d : ℕ) : ℝ) r = 0 → r = q) ∧
      ORR (((a + b : ℕ) : ℝ) * q) (((a + b : ℕ) : ℝ) * (1 - q))
        (((a + c : ℕ) : ℝ) - ((a + b : ℕ) : ℝ) * q)
        (((b + d : ℕ) : ℝ) - ((a + b : ℕ) : ℝ) + ((a + b : ℕ) : ℝ) * q) = x := by
  obtain ⟨h1, h2, hn, hnon⟩ := count_table_domain a b c d hcase hcontrol hcarrier hnoncarrier
  obtain ⟨q, hq, hroot⟩ := root_exists_in_unit_interval ((a + b : ℕ) : ℝ) x
    ((a + c : ℕ) : ℝ) ((b + d : ℕ) : ℝ) (by linarith) h1 h2
  refine ⟨q, hq, hroot, ?_, ?_⟩
  · intro r hr hrr
    exact root_unique_in_unit_interval _ _ _ _ hx hn h1 h2 r q hr hq hrr hroot
  · exact root_expected_table_or _ _ _ _ q (by linarith) hn hnon hq hroot

/-- Positive observed noncarrier cells ensure both implemented cutoffs are
interior. With a zero cell, an endpoint is possible and finite logs need a
separate policy. -/
theorem observed_cutoff_interior (c d : ℕ) (x : ℝ)
    (hc : 0 < c) (hd : 0 < d) (hx : 0 < x) :
    x * (c : ℝ) / (x * (c : ℝ) + (d : ℝ)) ∈ Set.Ioo (0 : ℝ) 1 := by
  have hcR : (0 : ℝ) < c := by exact_mod_cast hc
  have hdR : (0 : ℝ) < d := by exact_mod_cast hd
  have hxc := mul_pos hx hcR
  exact ⟨div_pos hxc (add_pos hxc hdR),
    (div_lt_one (add_pos hxc hdR)).mpr (by linarith)⟩

theorem observed_cutoff_eq_plugin (a b c d : ℕ) (x : ℝ) :
    p_plug_xR x ((a + c : ℕ) : ℝ) ((b + d : ℕ) : ℝ) ((a + b : ℕ) : ℝ) (a : ℝ) =
      x * (c : ℝ) / (x * (c : ℝ) + (d : ℝ)) := by
  unfold p_plug_xR
  push_cast
  congr 1 <;> ring

theorem observed_posterior_shapes (a b : ℕ) :
    a ≤ a + b ∧ (a + b - a + 1 = b + 1) ∧ 1 ≤ a + 1 ∧ 1 ≤ b + 1 := by omega

/-- Concrete score finiteness for the implemented cutoff pair x and 1. -/
theorem observed_score_positive (a b c d : ℕ) (x : ℝ)
    (hc : 0 < c) (hd : 0 < d) (hx : 0 < x) :
    0 < integratedScore a (a + b)
      (x * (c : ℝ) / (x * (c : ℝ) + (d : ℝ)))
      ((c : ℝ) / ((c : ℝ) + (d : ℝ))) := by
  apply integratedScore_pos
  · exact observed_cutoff_interior c d x hc hd hx
  · simpa using observed_cutoff_interior c d 1 hc hd zero_lt_one

/-- The fixed target and unconditional pi also give a positive finite score. -/
theorem count_fixed_score_positive (a b c d : ℕ) (x : ℝ) (hx : 1 < x)
    (hcase : 0 < a + c) (hcontrol : 0 < b + d)
    (hcarrier : 0 < a + b) (hnoncarrier : 0 < c + d) :
    ∃ q ∈ Set.Ioo (0 : ℝ) 1,
      Q ((a + b : ℕ) : ℝ) x ((a + c : ℕ) : ℝ) ((b + d : ℕ) : ℝ) q = 0 ∧
      0 < integratedScore a (a + b) q
        (((a + c : ℕ) : ℝ) / (((a + c : ℕ) : ℝ) + ((b + d : ℕ) : ℝ))) := by
  obtain ⟨q, hq, hr, _, _⟩ := count_fixed_root a b c d x hx hcase hcontrol hcarrier hnoncarrier
  exact ⟨q, hq, hr, integratedScore_pos _ _ _ _ hq (count_pi_interior a b c d hcase hcontrol)⟩

theorem observed_zero_cell_endpoints (c d : ℕ) (x : ℝ) (hx : 0 < x) :
    (c = 0 → x * (c : ℝ) / (x * (c : ℝ) + (d : ℝ)) = 0) ∧
    (0 < c → d = 0 → x * (c : ℝ) / (x * (c : ℝ) + (d : ℝ)) = 1) := by
  constructor
  · intro h
    simp [h]
  · intro hc hd
    have hcR : (0 : ℝ) < c := by exact_mod_cast hc
    simp [hd, ne_of_gt (mul_pos hx hcR)]

end CarfProofs.Projects.PS4LR
