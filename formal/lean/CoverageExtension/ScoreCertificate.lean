import CoverageExtension.IntegratedScore
import CoverageExtension.EvidenceTiers
import CarfProofs.Projects.PS4LR.RootCertificate

namespace CarfProofs.Projects.PS4LR

/-- Exact rational posterior tails; these are evaluated by the checker itself. -/
def scoreLowerTailR (a n : ℕ) (p : ℚ) : ℚ :=
  ∑ k ∈ Finset.Icc 0 a, (Nat.choose (n + 1) k : ℚ) * p ^ k * (1 - p) ^ (n + 1 - k)

def scoreUpperTailR (a n : ℕ) (p : ℚ) : ℚ :=
  ∑ k ∈ Finset.Icc (a + 1) (n + 1),
    (Nat.choose (n + 1) k : ℚ) * p ^ k * (1 - p) ^ (n + 1 - k)

def scoreRational (a n : ℕ) (u v : ℚ) : ℚ := scoreLowerTailR a n u / scoreUpperTailR a n v

theorem scoreRational_cast (a n : ℕ) (ha : a ≤ n) (u v : ℚ)
    (hu : u ∈ Set.Ioo (0 : ℚ) 1) (hv : v ∈ Set.Ioo (0 : ℚ) 1) :
    ((scoreRational a n u v : ℚ) : ℝ) = integratedScore a n (u : ℝ) (v : ℝ) := by
  rw [integratedScore_eq_finite_tails a n ha (u : ℝ) (v : ℝ)
    (by exact ⟨by exact_mod_cast hu.1, by exact_mod_cast hu.2⟩)
    (by exact ⟨by exact_mod_cast hv.1, by exact_mod_cast hv.2⟩)]
  unfold scoreRational scoreLowerTailR scoreUpperTailR
  push_cast
  rfl

/-- Exact counterpart of the real tier definition, for certificate evaluation. -/
def rationalTier (s : ℚ) : ℤ :=
  if (52 / 25 : ℚ) ^ 8 ≤ s then 4 else if s ≤ 1 / (52 / 25 : ℚ) ^ 8 then -4 else
  if (52 / 25 : ℚ) ^ 4 ≤ s then 3 else if s ≤ 1 / (52 / 25 : ℚ) ^ 4 then -3 else
  if (52 / 25 : ℚ) ^ 2 ≤ s then 2 else if s ≤ 1 / (52 / 25 : ℚ) ^ 2 then -2 else
  if (52 / 25 : ℚ) ^ 1 ≤ s then 1 else if s ≤ 1 / (52 / 25 : ℚ) ^ 1 then -1 else 0

theorem rationalTier_cast (s : ℚ) : rationalTier s = scoreTier (s : ℝ) := by
  have hp (k : ℕ) : (52 / 25 : ℝ) ^ k = (((52 / 25 : ℚ) ^ k : ℚ) : ℝ) := by
    push_cast
    rfl
  have hr (k : ℕ) : 1 / (52 / 25 : ℝ) ^ k = ((1 / (52 / 25 : ℚ) ^ k : ℚ) : ℝ) := by
    push_cast
    rfl
  unfold rationalTier scoreTier evidenceBase
  rw [hr 8, hr 4, hr 2, hr 1, hp 8, hp 4, hp 2, hp 1]
  simp only [Rat.cast_le]

/-- No supplied tail bound is trusted: exact finite sums at both bracket ends
are recomputed here. A positive lower score bound is required for finite tiers. -/
def scoreIntervalCondition (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) : Prop :=
  a ≤ n ∧ rootBracketCondition (n : ℚ) x N₁ N₂ lo hi ∧ 0 < v ∧ v < 1 ∧
    0 < lower ∧ lower ≤ scoreRational a n hi v ∧ scoreRational a n lo v ≤ upper

instance (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) :
    Decidable (scoreIntervalCondition a n x N₁ N₂ lo hi v lower upper) := by
  unfold scoreIntervalCondition
  infer_instance

def scoreIntervalCheck (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) : Bool :=
  decide (scoreIntervalCondition a n x N₁ N₂ lo hi v lower upper)

theorem scoreIntervalCheck_iff (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) :
    scoreIntervalCheck a n x N₁ N₂ lo hi v lower upper = true ↔
      scoreIntervalCondition a n x N₁ N₂ lo hi v lower upper := by
  simp only [scoreIntervalCheck, decide_eq_true_eq]

/-- Every accepted certificate encloses the exact score at the unique root. -/
theorem scoreIntervalCheck_sound (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ)
    (accepted : scoreIntervalCheck a n x N₁ N₂ lo hi v lower upper = true) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      (∀ r ∈ Set.Ioo (0 : ℝ) 1,
        Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) r = 0 → r = q) ∧
      integratedScore a n q (v : ℝ) ∈ Set.Icc (lower : ℝ) (upper : ℝ) := by
  obtain ⟨ha, hr, hv0, hv1, hL, hleft, hright⟩ :=
    (scoreIntervalCheck_iff a n x N₁ N₂ lo hi v lower upper).mp accepted
  have hrcheck := (rootBracketCheck_iff (n : ℚ) x N₁ N₂ lo hi).mpr hr
  obtain ⟨q, hq, hroot, huniq, _⟩ := rootBracketCheck_sound _ _ _ _ _ _ hrcheck
  rcases hr with ⟨_, _, _, _, _, hlo, horder, hhi, _, _⟩
  have hloR : (0 : ℝ) < lo := by exact_mod_cast hlo
  have hhiR : (hi : ℝ) < 1 := by exact_mod_cast hhi
  have hvR : (v : ℝ) ∈ Set.Ioo (0 : ℝ) 1 := ⟨by exact_mod_cast hv0, by exact_mod_cast hv1⟩
  have hloI : lo ∈ Set.Ioo (0 : ℚ) 1 := ⟨hlo, lt_of_le_of_lt horder hhi⟩
  have hhiI : hi ∈ Set.Ioo (0 : ℚ) 1 := ⟨lt_of_lt_of_le hlo horder, hhi⟩
  have hvI : v ∈ Set.Ioo (0 : ℚ) 1 := ⟨hv0, hv1⟩
  have hlR : (lower : ℝ) ≤ integratedScore a n (hi : ℝ) (v : ℝ) := by
    rw [← scoreRational_cast a n ha hi v hhiI hvI]
    exact_mod_cast hleft
  have huR : integratedScore a n (lo : ℝ) (v : ℝ) ≤ (upper : ℝ) := by
    rw [← scoreRational_cast a n ha lo v hloI hvI]
    exact_mod_cast hright
  refine ⟨q, hq, ?_, ?_, ?_⟩
  · simpa using hroot
  · intro r hr hrr
    exact huniq r hr (by simpa using hrr)
  · constructor
    · exact le_trans hlR (integratedScore_antitone a n q hi v
        (le_trans hloR.le hq.1) hq.2 hhiR.le hvR)
    · exact le_trans (integratedScore_antitone a n lo q v hloR.le hq.1
        (le_trans hq.2 hhiR.le) hvR) huR

/-- Squeezing an exact score certifies its tier when the two finite positive
bounds have the same tier. Otherwise this theorem supplies no tier decision. -/
theorem scoreTier_enclosure (s l u : ℝ) (hl : 0 < l) (hls : l ≤ s) (hsu : s ≤ u)
    (ht : scoreTier l = scoreTier u) : scoreTier s = scoreTier l := by
  have hs := lt_of_lt_of_le hl hls
  have hu := lt_of_lt_of_le hs hsu
  have h1 := signedTier_mono (evidencePoints_mono l s hl hls)
  have h2 := signedTier_mono (evidencePoints_mono s u hs hsu)
  rw [← scoreTier_eq_signedTier l hl, ← scoreTier_eq_signedTier s hs] at h1
  rw [← scoreTier_eq_signedTier s hs, ← scoreTier_eq_signedTier u hu, ← ht] at h2
  exact le_antisymm h2 h1

/-- A failed checker and a valid interval crossing tiers are distinct states. -/
inductive CertifiedDecision where
  | rejected
  | unresolved
  | certified (rank : ℤ)
  deriving DecidableEq, Repr

def certifiedScoreDecision (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) : CertifiedDecision :=
  if scoreIntervalCheck a n x N₁ N₂ lo hi v lower upper then
    if rationalTier lower = rationalTier upper then .certified (rationalTier lower)
    else .unresolved
  else .rejected

theorem certifiedScoreDecision_sound (a n : ℕ) (x N₁ N₂ lo hi v lower upper : ℚ) (rank : ℤ)
    (accepted : certifiedScoreDecision a n x N₁ N₂ lo hi v lower upper = .certified rank) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      (∀ r ∈ Set.Ioo (0 : ℝ) 1,
        Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) r = 0 → r = q) ∧
      scoreTier (integratedScore a n q (v : ℝ)) = rank := by
  unfold certifiedScoreDecision at accepted
  split_ifs at accepted with hc ht
  · obtain ⟨q, hq, hr, hu, hs⟩ := scoreIntervalCheck_sound _ _ _ _ _ _ _ _ _ _ hc
    have hL := ((scoreIntervalCheck_iff _ _ _ _ _ _ _ _ _ _).mp hc).2.2.2.2.1
    have hLR : (0 : ℝ) < lower := by exact_mod_cast hL
    have htR : scoreTier (lower : ℝ) = scoreTier (upper : ℝ) := by
      simpa only [rationalTier_cast] using ht
    have hrank : rationalTier lower = rank := CertifiedDecision.certified.inj accepted
    refine ⟨q, hq, hr, hu, ?_⟩
    rw [scoreTier_enclosure _ _ _ hLR hs.1 hs.2 htR, ← rationalTier_cast, hrank]

/-- Exact rational threshold comparisons support inclusive and strict sides.
A straddle is not an exact tie; equality follows only from singleton bounds. -/
theorem score_interval_thresholds (s : ℝ) (l u t : ℚ)
    (hls : (l : ℝ) ≤ s) (hsu : s ≤ (u : ℝ)) :
    (t ≤ l → (t : ℝ) ≤ s) ∧ (u < t → s < (t : ℝ)) ∧
    (u ≤ t → s ≤ (t : ℝ)) ∧ (t < l → (t : ℝ) < s) ∧
    (l = t → u = t → s = (t : ℝ)) := by
  constructor
  · intro h
    exact le_trans (by exact_mod_cast h) hls
  constructor
  · intro h
    exact lt_of_le_of_lt hsu (by exact_mod_cast h)
  constructor
  · intro h
    exact le_trans hsu (by exact_mod_cast h)
  constructor
  · intro h
    exact lt_of_lt_of_le (by exact_mod_cast h) hls
  · intro h1 h2
    subst l
    subst u
    exact le_antisymm hsu hls

/-- An exact tie requires accepted singleton score bounds at that threshold,
not merely a cutoff bracket or a score interval straddling it. -/
theorem scoreIntervalCheck_exact_tie_sound (a n : ℕ) (x N₁ N₂ lo hi v t : ℚ)
    (accepted : scoreIntervalCheck a n x N₁ N₂ lo hi v t t = true) :
    ∃ q ∈ Set.Icc (lo : ℝ) (hi : ℝ),
      Q (n : ℝ) (x : ℝ) (N₁ : ℝ) (N₂ : ℝ) q = 0 ∧
      integratedScore a n q (v : ℝ) = (t : ℝ) := by
  obtain ⟨q, hq, hr, _, hs⟩ := scoreIntervalCheck_sound _ _ _ _ _ _ _ _ _ _ accepted
  exact ⟨q, hq, hr, le_antisymm hs.2 hs.1⟩

end CarfProofs.Projects.PS4LR
