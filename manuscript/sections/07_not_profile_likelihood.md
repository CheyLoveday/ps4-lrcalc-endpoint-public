---
label: problem
---

Could the published construction be defended as a profile likelihood? This is the strongest orthodox defence of a data-dependent endpoint.

---
label: method
---

- In the standard profile likelihood partition, write theta = (psi, omega) where psi is the interest parameter and omega is nuisance.
- Profile likelihood for psi: `L_p(psi) = sup_omega L(psi, omega)`.
- Profile likelihood profiles out nuisance parameters while keeping the interest parameter fixed.
- In PS4-LRCalc: the parameter being tested is p (or equivalently the OR target x). The endpoint is constructed from c = N1 - a and d = N2 - b. But a is sufficient for p under the carrier-conditional binomial.
- Therefore the hypothesis endpoint for the interest parameter is defined through a function of its own sufficient statistic.

---
label: result
---

Profile likelihood profiles out nuisance parameters while keeping the interest parameter fixed. The published construction does the opposite: it defines the hypothesis region for the interest parameter through a function of that parameter's own sufficient statistic.

The neutral-cutoff displacement identity `p_plug(1) - pi = -(a - n*pi)/(N - n)` is a constant multiple of the score-like deviation of the sufficient statistic from its neutral-boundary expectation. A valid profile likelihood construction cannot produce a shift of this form.

The same argument rules out the empirical Bayes defence: an empirical Bayes construction estimates nuisance hyperparameters from the data. It does not redefine the hypothesis about the interest parameter as a function of the interest parameter's own sufficient statistic.

---
label: discussion
---

Neither profile likelihood nor empirical Bayes provides a framework under which the published cutoff definition is valid. The distinguishing feature of the published method is that the hypothesis region for the interest parameter is itself a function of the sufficient statistic for that parameter. This is not an instance of any standard data-adaptive cutoff definition.
