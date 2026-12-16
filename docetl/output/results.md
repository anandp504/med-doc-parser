# Lymphoma routing pilot results

The local DocETL pipeline recovered **9 of 10 expected condition–destination pairs**. The saved page-at-a-time extraction recovered **5 of 10**. This measures recall on selected cases from one guideline. The model also emitted unsupported or incomplete routes.

| PDF page and checks | Previous extractor | DocETL pilot | What changed |
| --- | ---: | ---: | --- |
| 8 · Unfit for R-CHOP → Step 5 | 0/1 | 0/1 | The previous route points to the fit pathway. The pilot finds Step 5 on p. 10 for four individual criteria, but loses the overall fitness decision. |
| 14 · Both relapse-timing branches | 0/2 | 2/2 | Both numbered destinations resolve to the correct pages. The early branch preserves “within 12 months OR progression on R-CHOP.” |
| 15 · Two fitness branches and three response branches | 3/5 | 5/5 | The pilot adds the missing ASCT and CAR-T destinations. One ASCT evidence quote fails exact matching because the text continues onto p. 16. |
| 23 · Low and high tumour burden | 2/2 | 2/2 | Both recover the main treatment choices once burden is known. The pilot also resolves Step 3 to p. 24. |
| **Total** | **5/10** | **9/10** | One point per expected pair. Review notes alone earn no credit. |

**Prognosis versus treatment.** The old output adds three unsupported routes from FLIPI risk directly to treatment. The pilot identifies FLIPI as prognostic and adds zero such routes. This exclusion is scored separately from the ten expected routes.

**Cross-page linking.** The pilot located all four expected destination pages. Three of four retained the complete originating condition as a single route. The previous output had no cross-page links.

**Extra routes still matter.** On p. 8, the pilot lets a single favourable feature such as normal cardiac function establish fitness. On p. 23, it emits a dose as its own destination and omits the watchful-waiting preference qualifier for optional rituximab that continues on p. 24. These problems survive quote matching. Of 30 emitted routes, 29 passed the automated quote and reference checks. That count measures mechanical checks only. A clinical precision estimate would require adjudicating every proposed route against an exhaustive reference.

**Abbreviations.** On a separate spot-check of 11 explicit chapter-specific definitions, the exact-initials helper recovered 9 and the baseline's abbreviation fields recovered 3. The checked terms were DLBCL, PMBCL, EOT, CMR, PR, DHL and HD-MTX on pp. 8–10, ASCT on pp. 14–17, and ULN, CR and PR on pp. 23–24. PR was checked independently in two chapters. The helper missed ULN and HD-MTX. This result measures the Python helper, independently of model accuracy.

**Runtime.** Four uncached DocETL map records took 370.43 seconds on the local M2. An identical rerun took 0.03 seconds inside the runner and produced identical page records. Timings exclude Docling preparation and Python startup.

**Method.** Both runs used the same MedGemma 2 E4B GGUF weights. The baseline received page images and text and produced a general workflow graph. The pilot read Docling text, received a heading index from nine manually grouped context pages, and extracted a narrower route schema. The expected cases came from the PDF, independently of the model prompt. Several pages were selected because of known baseline failures. The observed gain belongs to the combined pipeline design. Held-out guidelines and clinician review are still needed for a deployment estimate.

[Source PDF](../../Lymphoma_Guidelines-2026.pdf) · [Previous output](../../original-extractor/output/lymphoma-workflow-extraction.json) · [Pilot output](pilot-output.json) · [Source checks](../rubric.md) · [Replay the comparison](../README.md)
