# Crosswalk: old syllabus (exams up to Nov 2024) to latest syllabus (first exams May 2025)

Physics rows are checked (see below); machine-readable copy: `crosswalk-physics.json`. Chemistry and Biology are DRAFTS written from memory of both guides: verify every row against the official IB subject guides before building the categorizer. Rows marked `?` are the ones I'm least sure about.

How to read it: "to" lists the 2025 codes the old subtopic maps to, primary first. `split` means the old subtopic spans several new ones, so the keyword rules or LLM step decide per question. `legacy-only` means the content is not in the 2025 syllabus. `skills` means it is now a tool/skills item, not a topic.

Maths needs no crosswalk (AA and AI unchanged since 2021).

---

## Physics (checked against the 2025 guide and a 2016-vs-2025 changes document)

Status: removals below were confirmed by searching the official 2025 syllabus text (the terms are absent), except where a row says otherwise. Still draft for part-level mapping of old papers; the old 2016 guide itself has not been read.

2025 topics: A.1 Kinematics, A.2 Forces and momentum, A.3 Work energy and power, A.4 Rigid body mechanics (HL), A.5 Galilean and special relativity (HL), B.1 Thermal energy transfers, B.2 Greenhouse effect, B.3 Gas laws, B.4 Thermodynamics (HL), B.5 Current and circuits, C.1 Simple harmonic motion, C.2 Wave model, C.3 Wave phenomena, C.4 Standing waves and resonance, C.5 Doppler effect, D.1 Gravitational fields, D.2 Electric and magnetic fields, D.3 Motion in electromagnetic fields, D.4 Induction (HL), E.1 Structure of the atom, E.2 Quantum physics (HL), E.3 Radioactive decay, E.4 Fission, E.5 Fusion and stars. Skills: T1-T3, I1-I3.

| Old | Old title | to | Removed from the new syllabus (legacy-only content inside this old topic) |
|---|---|---|---|
| 1.1, 1.2 | Measurements, uncertainties and errors | skills T3, I2 | not a topic any more; taught in context |
| 1.3 | Vectors and scalars | skills T3 | used inside A.1, A.2 |
| 2.1 | Motion | A.1 | |
| 2.2 | Forces | A.2 | |
| 2.3 | Work, energy, power | A.3 | |
| 2.4 | Momentum and impulse | A.2 | |
| 3.1 | Thermal concepts | B.1 | |
| 3.2 | Modelling a gas | B.3 | |
| 4.1 | Oscillations | C.1 | |
| 4.2, 4.3 | Travelling waves, wave characteristics | C.2 | |
| 4.4 | Wave behaviour | C.3 | NOT polarization or Malus's law (dropped in 2025: tag legacy-only) |
| 4.5 | Standing waves | C.4 | |
| 5.1 | Electric fields | D.2 | |
| 5.2 | Heating effect of currents | B.5 | |
| 5.3 | Electric cells | B.5 | Kirchhoff's laws, secondary cells, terminal potential difference (by name; internal resistance stays) |
| 5.4 | Magnetic effects of currents | D.3, D.2 | |
| 6.1 | Circular motion | A.2 | |
| 6.2 | Newton's law of gravitation | D.1 | |
| 7.1 | Discrete energy and radioactivity | E.1, E.3 | split: spectra to E.1, decay to E.3 |
| 7.2 | Nuclear reactions | E.3, E.4, E.5 | split |
| 7.3 | Structure of matter | legacy-only | quarks, leptons, hadrons, conservation laws, exchange particles, Feynman diagrams, Higgs |
| 8.1 | Energy sources | legacy-only | renewable and non-renewable sources, power stations, wind, hydro. Exception: "energy density of the fuel sources" is in A.3; fission plant parts are E.4 |
| 8.2 | Thermal energy transfer | B.1, B.2 | split: black body and radiation to B.1, albedo and greenhouse to B.2 |
| 9.1 | Simple harmonic motion (HL) | C.1 | |
| 9.2 | Single-slit diffraction (HL) | C.3 | |
| 9.3 | Interference (HL) | C.3 | thin-film interference |
| 9.4 | Resolution (HL) | legacy-only | Rayleigh criterion, resolvance |
| 9.5 | Doppler effect (HL) | C.5 | |
| 10.1 | Describing fields (HL) | D.1, D.2 | split |
| 10.2 | Fields at work (HL) | D.1, D.2 | split: orbits and escape speed to D.1, electric potential to D.2 |
| 11.1 | Electromagnetic induction (HL) | D.4 | |
| 11.2 | Power generation and transmission (HL) | legacy-only | rms values, transformers, rectification |
| 11.3 | Capacitance (HL) | legacy-only | capacitors, dielectrics, charge and discharge |
| 12.1 | Interaction of matter with radiation (HL) | E.2 | pair production and annihilation, wave function, uncertainty principle, tunnelling |
| 12.2 | Nuclear physics (HL) | E.3, E.1 | split |
| Opt A | Relativity | A.5 | relativistic momentum and energy, general relativity, black holes, lensing |
| Opt B | Engineering physics | A.4, B.4, C.4 | rotation to A.4, thermodynamics to B.4, damping and resonance to C.4. Viscous drag and buoyancy are now in A.2. Fluid dynamics (Bernoulli, Reynolds) and Q factor are legacy-only |
| Opt C | Imaging | legacy-only | the whole option: lenses, aberrations, microscopes, telescopes, fibre optics, medical imaging |
| Opt D | Astrophysics | E.5, B.1, E.1 | luminosity and brightness to B.1, spectra to E.1, stars to E.5. Cosmology (Big Bang, Hubble), neutron stars, black holes, galaxies are legacy-only |

Use in the categorizer: a question on legacy-only content gets `topics: ["legacy-only"]`. A question that mixes legacy-only and current content gets its current topic first.

---

## Chemistry

2025 topics: S1.1 particulate nature of matter, S1.2 nuclear atom, S1.3 electron configurations, S1.4 the mole, S1.5 ideal gases, S2.1 ionic model, S2.2 covalent model, S2.3 metallic model, S2.4 models to materials, S3.1 periodic table, S3.2 functional groups, R1.1 measuring enthalpy changes, R1.2 energy cycles, R1.3 energy from fuels, R1.4 entropy and spontaneity (HL), R2.1 amount of chemical change, R2.2 rate, R2.3 extent, R3.1 proton transfer, R3.2 electron transfer, R3.3 electron sharing, R3.4 electron-pair sharing.

| Old | Old title | to | Note |
|---|---|---|---|
| 1.1, 1.2 | Mole concept | S1.4 | |
| 1.3 | Reacting masses and volumes | S1.4, R2.1, S1.5 | split: limiting reagent/yield to R2.1, gases to S1.5 |
| 2.1 | The nuclear atom | S1.2 | |
| 2.2 | Electron configuration | S1.3 | |
| 3.1, 3.2 | Periodic table, periodic trends | S3.1 | |
| 4.1 | Ionic bonding | S2.1 | |
| 4.2, 4.3 | Covalent bonding and structures | S2.2 | |
| 4.4 | Intermolecular forces | S2.2 | |
| 4.5 | Metallic bonding | S2.3 | |
| 5.1 | Measuring energy changes | R1.1 | |
| 5.2, 5.3 | Hess's law, energy cycles | R1.2 | |
| 5.4 | Entropy and spontaneity (HL) | R1.4 | |
| 6 | Chemical kinetics | R2.2 | |
| 7 | Equilibrium | R2.3 | |
| 8 | Acids and bases | R3.1 | |
| 9 | Redox (incl. electrochemical cells) | R3.2 | |
| 10.1 | Organic fundamentals | S3.2 | |
| 10.2 | Functional group chemistry | S3.2, R3.3, R3.4 | split: radical substitution to R3.3; nucleophilic substitution and electrophilic addition to R3.4 |
| 11.1, 11.2 | Uncertainty, graphs | skills | |
| 11.3 | Spectroscopic identification | S3.2 | |
| 12 | Atomic structure (HL) | S1.2, S1.3 | |
| 13 | The transition metals (HL) | S3.1 | ? d-block and complexes |
| 14 | Bonding (HL) | S2.2, S2.4 | split |
| 15 | Energetics (HL) | R1.2, R1.4 | split |
| 16 | Kinetics (HL) | R2.2 | |
| 17 | Equilibrium (HL) | R2.3 | |
| 18 | Acids and bases (HL) | R3.1 | |
| 19 | Redox (HL) | R3.2 | |
| 20 | Organic (HL) | R3.3, R3.4, S3.2 | split |
| 21 | Measurement and analysis (HL) | S3.2, skills | |
| Opt A | Materials | S2.4 | ? partly legacy-only |
| Opt B | Biochemistry | legacy-only | ? |
| Opt C | Energy | R1.3, R3.2 | fuels to R1.3, fuel cells to R3.2 |
| Opt D | Medicinal chemistry | legacy-only | ? |

---

## Biology

2025 topics: A1.1 Water, A1.2 Nucleic acids, A2.1 Origins of cells, A2.2 Cell structure, A2.3 Viruses (HL), A3.1 Diversity of organisms, A3.2 Classification and cladistics (HL), A4.1 Evolution and speciation, A4.2 Conservation of biodiversity, B1.1 Carbohydrates and lipids, B1.2 Proteins, B2.1 Membranes and transport, B2.2 Organelles and compartmentalization, B2.3 Cell specialization, B3.1 Gas exchange, B3.2 Transport, B3.3 Muscle and motility (HL), B4.1 Adaptation to environment, B4.2 Ecological niches, C1.1 Enzymes and metabolism, C1.2 Cell respiration, C1.3 Photosynthesis, C2.1 Chemical signalling, C2.2 Neural signalling, C3.1 Integration of body systems, C3.2 Defence against disease, C4.1 Populations and communities, C4.2 Transfers of energy and matter, D1.1 DNA replication, D1.2 Protein synthesis, D1.3 Mutations and gene editing, D2.1 Cell and nuclear division, D2.2 Gene expression (HL), D2.3 Water potential, D3.1 Reproduction, D3.2 Inheritance, D3.3 Homeostasis, D4.1 Natural selection, D4.2 Stability and change, D4.3 Climate change.

| Old | Old title | to | Note |
|---|---|---|---|
| 1.1, 1.2 | Intro to cells, ultrastructure | A2.2, B2.2 | |
| 1.3, 1.4 | Membrane structure, transport | B2.1 | |
| 1.5 | Origin of cells | A2.1 | |
| 1.6 | Cell division | D2.1 | |
| 2.1 | Molecules to metabolism | B1.1, C1.1 | split |
| 2.2 | Water | A1.1 | |
| 2.3 | Carbohydrates and lipids | B1.1 | |
| 2.4 | Proteins | B1.2 | |
| 2.5 | Enzymes | C1.1 | |
| 2.6 | DNA and RNA structure | A1.2 | |
| 2.7 | Replication, transcription, translation | D1.1, D1.2 | split |
| 2.8 | Cell respiration | C1.2 | |
| 2.9 | Photosynthesis | C1.3 | |
| 3.1 | Genes | A1.2, D1.3 | split |
| 3.2 | Chromosomes | D2.1, D3.2 | split |
| 3.3 | Meiosis | D3.1 | ? |
| 3.4 | Inheritance | D3.2 | |
| 3.5 | Genetic modification and biotechnology | D1.3 | ? |
| 4.1 | Species, communities, ecosystems | C4.1, B4.2 | split |
| 4.2, 4.3 | Energy flow, carbon cycling | C4.2 | |
| 4.4 | Climate change | D4.3 | |
| 5.1 | Evidence for evolution | A4.1 | |
| 5.2 | Natural selection | D4.1 | |
| 5.3, 5.4 | Classification, cladistics | A3.1, A3.2 | |
| 6.1 | Digestion and absorption | legacy-only | ? mostly removed |
| 6.2 | Blood system | B3.2 | |
| 6.3 | Defence against disease | C3.2 | |
| 6.4 | Gas exchange | B3.1 | |
| 6.5 | Neurons and synapses | C2.2 | |
| 6.6 | Hormones, homeostasis, reproduction | C3.1, D3.3, D3.1 | split |
| 7.1 | DNA structure and replication (HL) | A1.2, D1.1 | |
| 7.2, 7.3 | Transcription, translation (HL) | D1.2, D2.2 | split |
| 8 | Metabolism, respiration, photosynthesis (HL) | C1.1, C1.2, C1.3 | split by subtopic |
| 9.1, 9.2 | Xylem and phloem transport (HL) | B3.2 | |
| 9.3 | Plant growth (HL) | C2.1 | ? |
| 9.4 | Plant reproduction (HL) | D3.1 | |
| 10.1 | Meiosis (HL) | D3.1 | |
| 10.2 | Inheritance (HL) | D3.2 | |
| 10.3 | Gene pools and speciation (HL) | A4.1, D4.1 | split |
| 11.1 | Antibody production (HL) | C3.2 | |
| 11.2 | Movement (HL) | B3.3 | |
| 11.3 | Kidney, osmoregulation (HL) | D3.3 | |
| 11.4 | Sexual reproduction (HL) | D3.1 | |
| Opt A | Neurobiology and behaviour | C2.2 | ? partly legacy-only |
| Opt B | Biotechnology and bioinformatics | D1.3 | ? partly legacy-only |
| Opt C | Ecology and conservation | A4.2, D4.2, C4.1 | split |
| Opt D | Human physiology | mixed | per subtopic, ? |
