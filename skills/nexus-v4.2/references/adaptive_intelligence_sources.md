# Adaptive Intelligence Control — Research Basis

This reference list informs the design principles; it does not mean NEXUS is certified or that these sources validate every implementation rule. Check current editions and applicability before relying on them in a live project.

1. **OECD (2025), Applying Regulatory Impact Assessment at Regulatory Authorities.** Supports proportionality: analytical depth should reflect expected impact, constraints, and assessment context; minimum analysis must remain accurate, evidence-based, and fit for the decision.
   - https://www.oecd.org/content/dam/oecd/en/publications/reports/2025/10/applying-regulatory-impact-assessment-at-regulatory-authorities_18a99d8f/0b5ea522-en.pdf
2. **MacDonald et al. (2024), Searching for studies: A guide to information retrieval for Campbell systematic reviews.** Discusses diminishing returns, search stopping considerations, key-study checks, and the need to be more cautious when evidence is scarce.
   - https://pmc.ncbi.nlm.nih.gov/articles/PMC11386270/
   - DOI: https://doi.org/10.1002/cl2.1433
3. **ICH Q9(R1), Quality Risk Management.** Risk-based formality should increase with decision importance, uncertainty, and complexity; lower-risk matters may use less formal approaches. The linked 2021 PDF is a Step 2 consultation draft, not the adopted final text. For regulated use, verify the adopted ICH Q9(R1) guideline and current local implementation with the relevant regulator; do not cite the draft as the operative guideline.
   - https://database.ich.org/sites/default/files/ICH_Q9-R1_Document_Step2_Guideline_2021_1118.pdf
4. **NASA Systems Engineering Handbook, NASA SP-2016-6105 Rev2.** Supports bidirectional requirements traceability, controlled change evaluation, and removal of unjustified/gold-plated requirements.
   - https://www.nasa.gov/wp-content/uploads/2018/09/nasa_systems_engineering_handbook_0.pdf
5. **Hoomans et al. (2012), Systematizing the Use of Value of Information Analysis in Prioritizing Systematic Reviews, AHRQ / NCBI Bookshelf.** Supports using staged, lower-cost VoI approaches before more costly modeling, and considering whether new information can change decisions enough to justify its cost.
   - https://www.ncbi.nlm.nih.gov/books/NBK107284/
6. **Computer-assisted screening in systematic evidence synthesis requires robust and well-evaluated stopping criteria (2024).** Warns that early stopping carries risk and that confidence/recall targets and transparent rationale matter. Use as a caution against simplistic saturation-only rules.
   - https://pmc.ncbi.nlm.nih.gov/articles/PMC11583672/

## Design synthesis
- Proportionality determines the amount of analysis; it does not waive mandatory steps or safeguards.
- Search saturation is a useful signal, not proof of completeness.
- High-stakes decisions need more formal evidence and risk controls.
- Additional research is justified when it can change a consequential decision or reduce important uncertainty.
- Traceability prevents unsupported requirements and decorative complexity.
