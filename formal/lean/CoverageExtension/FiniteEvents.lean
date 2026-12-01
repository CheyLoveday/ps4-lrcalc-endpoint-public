import CarfProofs.Projects.PS4LR.FiniteBinomial
import CoverageExtension.ScoreStates

namespace CarfProofs.Projects.PS4LR

/-- Event sets are intersected with the sampling support; off-support labels
cannot add probability. The parameter domain is supplied by theorems. -/
noncomputable def eventProbability (n : ℕ) (p : ℝ) (s : Finset ℕ) : ℝ :=
  ∑ k ∈ (Finset.range (n + 1) ∩ s), binomialMass n p k

theorem eventProbability_nonneg (n : ℕ) (p : ℝ) (hp : 0 ≤ p) (hp1 : p ≤ 1)
    (s : Finset ℕ) : 0 ≤ eventProbability n p s := by
  exact Finset.sum_nonneg (fun k _ => binomialMass_nonneg n k p hp hp1)

theorem eventProbability_support (n : ℕ) (p : ℝ) :
    eventProbability n p (Finset.range (n + 1)) = 1 := by
  simpa [eventProbability] using binomialMass_sum n p

theorem eventProbability_mono (n : ℕ) (p : ℝ) (hp : 0 ≤ p) (hp1 : p ≤ 1)
    (s t : Finset ℕ) (hst : s ⊆ t) :
    eventProbability n p s ≤ eventProbability n p t := by
  apply Finset.sum_le_sum_of_subset_of_nonneg
  · exact Finset.inter_subset_inter_left hst
  · intro k _ _
    exact binomialMass_nonneg n k p hp hp1

theorem eventProbability_le_one (n : ℕ) (p : ℝ) (hp : 0 ≤ p) (hp1 : p ≤ 1)
    (s : Finset ℕ) : eventProbability n p s ≤ 1 := by
  unfold eventProbability
  calc
    _ ≤ ∑ k ∈ Finset.range (n + 1), binomialMass n p k :=
      Finset.sum_le_sum_of_subset_of_nonneg Finset.inter_subset_left
        (fun k _ _ => binomialMass_nonneg n k p hp hp1)
    _ = 1 := binomialMass_sum n p

theorem eventProbability_disjoint_union (n : ℕ) (p : ℝ) (s t : Finset ℕ)
    (hst : Disjoint s t) :
    eventProbability n p (s ∪ t) = eventProbability n p s + eventProbability n p t := by
  unfold eventProbability
  rw [Finset.inter_union_distrib_left, Finset.sum_union]
  exact hst.mono Finset.inter_subset_right Finset.inter_subset_right

theorem eventProbability_complement (n : ℕ) (p : ℝ) (s : Finset ℕ) :
    eventProbability n p s +
      eventProbability n p (Finset.range (n + 1) \ s) = 1 := by
  have hd : Disjoint (Finset.range (n + 1) ∩ s) (Finset.range (n + 1) \ s) := by
    simp only [Finset.disjoint_left, Finset.mem_inter, Finset.mem_sdiff]
    aesop
  have hu : (Finset.range (n + 1) ∩ s) ∪ (Finset.range (n + 1) \ s) =
      Finset.range (n + 1) := by ext k; simp; tauto
  have h := eventProbability_disjoint_union n p _ _ hd
  rw [hu, eventProbability_support] at h
  simpa [eventProbability, Finset.inter_assoc] using h.symm

/-- Eligibility is independent of the numerical rank: None is unavailable,
whereas some 0 is an available neutral/inconclusive rank. -/
noncomputable def eligibleEvent (n : ℕ) (eligible : ℕ → Prop) [DecidablePred eligible]
    (r : ℕ → Prop) [DecidablePred r] : Finset ℕ :=
  (Finset.range (n + 1)).filter (fun k => eligible k ∧ r k)

theorem tier_event_partition (n : ℕ) (eligible : ℕ → Prop) [DecidablePred eligible]
    (ti tf : ℕ → ℤ) :
    eligibleEvent n eligible (fun k => ti k ≠ tf k) =
      eligibleEvent n eligible (fun k => tf k < ti k) ∪
      eligibleEvent n eligible (fun k => ti k < tf k) ∧
    Disjoint (eligibleEvent n eligible (fun k => tf k < ti k))
      (eligibleEvent n eligible (fun k => ti k < tf k)) := by
  constructor
  · ext k
    simp only [eligibleEvent, Finset.mem_filter, Finset.mem_range, Finset.mem_union]
    constructor
    · rintro ⟨hk, he, hne⟩
      rcases lt_or_gt_of_ne hne with h | h
      · exact Or.inr ⟨hk, he, h⟩
      · exact Or.inl ⟨hk, he, h⟩
    · rintro (⟨hk, he, h⟩ | ⟨hk, he, h⟩)
      · exact ⟨hk, he, ne_of_gt h⟩
      · exact ⟨hk, he, ne_of_lt h⟩
  · simp only [Finset.disjoint_left, eligibleEvent, Finset.mem_filter, Finset.mem_range]
    intro k h1 h2
    omega

theorem tier_disagreement_probability (n : ℕ) (p : ℝ)
    (eligible : ℕ → Prop) [DecidablePred eligible] (ti tf : ℕ → ℤ) :
    eventProbability n p (eligibleEvent n eligible (fun k => ti k ≠ tf k)) =
      eventProbability n p (eligibleEvent n eligible (fun k => tf k < ti k)) +
      eventProbability n p (eligibleEvent n eligible (fun k => ti k < tf k)) := by
  obtain ⟨hu, hd⟩ := tier_event_partition n eligible ti tf
  rw [hu, eventProbability_disjoint_union n p _ _ hd]

/-- The complement is relative to eligibility; excluded mass is retained. -/
theorem eligible_agreement_disagreement (n : ℕ) (p : ℝ)
    (eligible : ℕ → Prop) [DecidablePred eligible] (ti tf : ℕ → ℤ) :
    eventProbability n p (eligibleEvent n eligible (fun k => ti k = tf k)) +
      eventProbability n p (eligibleEvent n eligible (fun k => ti k ≠ tf k)) =
      eventProbability n p (eligibleEvent n eligible (fun _ => True)) := by
  have hd : Disjoint (eligibleEvent n eligible (fun k => ti k = tf k))
      (eligibleEvent n eligible (fun k => ti k ≠ tf k)) := by
    simp [eligibleEvent, Finset.disjoint_left]
    aesop
  rw [← eventProbability_disjoint_union n p _ _ hd]
  congr 1
  ext k
  simp [eligibleEvent]
  tauto

theorem eligible_excluded_probability (n : ℕ) (p : ℝ)
    (eligible : ℕ → Prop) [DecidablePred eligible] :
    eventProbability n p (eligibleEvent n eligible (fun _ => True)) +
      eventProbability n p (eligibleEvent n (fun k => ¬ eligible k) (fun _ => True)) = 1 := by
  have he : eligibleEvent n (fun k => ¬ eligible k) (fun _ => True) =
      Finset.range (n + 1) \ eligibleEvent n eligible (fun _ => True) := by
    ext k
    simp [eligibleEvent]
    tauto
  rw [he]
  exact eventProbability_complement n p _

/-- Merging all nonpositive tiers cannot create new disagreement. -/
theorem positive_disagreement_subset (n : ℕ) (eligible : ℕ → Prop) [DecidablePred eligible]
    (ti tf : ℕ → ℤ) :
    eligibleEvent n eligible (fun k => max (ti k) 0 ≠ max (tf k) 0) ⊆
      eligibleEvent n eligible (fun k => ti k ≠ tf k) := by
  intro k hk
  simp only [eligibleEvent, Finset.mem_filter] at hk ⊢
  exact ⟨hk.1, hk.2.1, fun he => hk.2.2 (congrArg (fun z : ℤ => max z 0) he)⟩

theorem positive_disagreement_probability_le (n : ℕ) (p : ℝ) (hp : 0 ≤ p) (hp1 : p ≤ 1)
    (eligible : ℕ → Prop) [DecidablePred eligible] (ti tf : ℕ → ℤ) :
    eventProbability n p (eligibleEvent n eligible (fun k => max (ti k) 0 ≠ max (tf k) 0)) ≤
      eventProbability n p (eligibleEvent n eligible (fun k => ti k ≠ tf k)) := by
  exact eventProbability_mono n p hp hp1 _ _ (positive_disagreement_subset n eligible ti tf)

/-- Concrete optional-rank adapter. The value used for a missing rank is
irrelevant because paired availability is tested first. -/
noncomputable def pairedTierEvent (n : ℕ) (i f : ℕ → Option ℤ)
    (r : ℤ → ℤ → Prop) [DecidableRel r] : Finset ℕ :=
  eligibleEvent n (fun k => pairedScoreable (i k) (f k))
    (fun k => r ((i k).getD 0) ((f k).getD 0))

theorem paired_missing_excluded (n k : ℕ) (i f : ℕ → Option ℤ)
    (r : ℤ → ℤ → Prop) [DecidableRel r] (h : i k = none ∨ f k = none) :
    k ∉ pairedTierEvent n i f r := by
  intro hk
  have hav : pairedScoreable (i k) (f k) := (Finset.mem_filter.mp hk).2.1
  rcases h with hi | hf
  · have hiSome := hav.1
    simp [hi] at hiSome
  · have hfSome := hav.2
    simp [hf] at hfSome

theorem paired_disagreement_probability (n : ℕ) (p : ℝ) (i f : ℕ → Option ℤ) :
    eventProbability n p (pairedTierEvent n i f (fun x y => x ≠ y)) =
      eventProbability n p (pairedTierEvent n i f (fun x y => y < x)) +
      eventProbability n p (pairedTierEvent n i f (fun x y => x < y)) := by
  exact tier_disagreement_probability n p _ (fun k => (i k).getD 0) (fun k => (f k).getD 0)

end CarfProofs.Projects.PS4LR
