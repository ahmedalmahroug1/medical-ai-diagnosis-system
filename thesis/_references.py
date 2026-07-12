# -*- coding: utf-8 -*-
"""
thesis/_references.py
---------------------
The SINGLE consolidated reference list for the whole thesis (the Sabratha template wants one list
at the end, not per-chapter). Union of every work cited across chapters, deduplicated and sorted
alphabetically by first author, in the template's author-year format. Each entry is a
(text, flagged) tuple; flagged=True highlights the two works that have NO source PDF in papers/
(Vaswani 2017, Zhou/MetaRAG 2024) for the user to verify. `make_thesis.py` renders this once after
Chapter 6.
"""

ALL_REFERENCES = [
    ("Asai, A., Wu, Z., Wang, Y., Sil, A., and Hajishirzi, H., (2024), Self-RAG: Learning to "
     "retrieve, generate, and critique through self-reflection, International Conference on "
     "Learning Representations (ICLR).", False),
    ("Balogh, E. P., Miller, B. T., and Ball, J. R. (eds.), (2015), Improving Diagnosis in Health "
     "Care, National Academies Press (Institute of Medicine), Washington, DC.", True),
    ("Bolton, E., Venigalla, A., Yasunaga, M., Hall, D., Xiong, B., Lee, T., Daneshjou, R., "
     "Frankle, J., Liang, P., Carbin, M., and Manning, C. D., (2024), BioMedLM: A 2.7B parameter "
     "language model trained on biomedical text, arXiv preprint arXiv:2403.18421.", False),
    ("Chen, X., Yi, H., You, M., Liu, W., et al., (2025), Enhancing diagnostic capability with "
     "multi-agents conversational large language models, npj Digital Medicine.", False),
    ("Elstein, A. S., Shulman, L. S., and Sprafka, S. A., (1978), Medical Problem Solving: An "
     "Analysis of Clinical Reasoning, Harvard University Press, Cambridge, MA.", True),
    ("Fan, Z., Wei, L., et al., (2025), AI Hospital: Benchmarking large language models in a "
     "multi-agent medical interaction simulator, Proceedings of the 31st International Conference "
     "on Computational Linguistics (COLING): 10183-10213.", False),
    ("Fansi Tchango, A., Goel, R., Wen, Z., Martel, J., and Ghosn, J., (2022), DDXPlus: A new "
     "dataset for automatic medical diagnosis, Advances in Neural Information Processing Systems "
     "(NeurIPS), Datasets and Benchmarks Track.", False),
    ("Graber, M. L., Franklin, N., and Gordon, R., (2005), Diagnostic error in internal medicine, "
     "Archives of Internal Medicine, 165(13): 1493-1499.", True),
    ("Kassirer, J. P., (1989), Diagnostic reasoning, Annals of Internal Medicine, 110(11): "
     "893-900.", True),
    ("Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., et al., (2020), "
     "Retrieval-augmented generation for knowledge-intensive NLP tasks, Advances in Neural "
     "Information Processing Systems (NeurIPS).", False),
    ("Nori, H., Lee, Y. T., Zhang, S., Carignan, D., et al., (2023), Can generalist foundation "
     "models outcompete special-purpose tuning? A case study in medicine, arXiv preprint "
     "arXiv:2311.16452.", False),
    ("Norman, G., (2005), Research in clinical reasoning: past history and current trends, Medical "
     "Education, 39(4): 418-427.", True),
    ("Rackauckas, Z., (2024), RAG-Fusion: A new take on retrieval-augmented generation, arXiv "
     "preprint arXiv:2402.03367.", False),
    ("Singhal, K., Azizi, S., Tu, T., Mahdavi, S. S., et al., (2023a), Large language models "
     "encode clinical knowledge, Nature, 620: 172-180.", False),
    ("Singhal, K., Tu, T., Gottweis, J., Sayres, R., et al., (2023b), Towards expert-level "
     "medical question answering with large language models, arXiv preprint arXiv:2305.09617.",
     False),
    ("Sox, H. C., Higgins, M. C., and Owens, D. K., (2013), Medical Decision Making, 2nd ed., "
     "Wiley-Blackwell, Oxford.", True),
    ("Tang, X., Zou, A., Zhang, Z., Li, Z., Zhao, Y., Zhang, X., Cohan, A., and Gerstein, M., "
     "(2024), MedAgents: Large language models as collaborators for zero-shot medical reasoning, "
     "Findings of the Association for Computational Linguistics: ACL 2024: 599-621.", False),
    ("Tu, T., Palepu, A., Schaekermann, M., Saab, K., et al., (2024), Towards conversational "
     "diagnostic AI, arXiv preprint arXiv:2401.05654.", False),
    ("Vaswani, A., Shazeer, N., Parmar, N., Uszkoreit, J., Jones, L., Gomez, A. N., Kaiser, L., "
     "and Polosukhin, I., (2017), Attention is all you need, Advances in Neural Information "
     "Processing Systems (NeurIPS).", True),
    ("Wu, C., Lin, W., Zhang, X., Zhang, Y., Wang, Y., and Xie, W., (2023), PMC-LLaMA: Towards "
     "building open-source language models for medicine, arXiv preprint arXiv:2304.14454.", False),
    ("Xiong, G., Jin, Q., Wang, X., Zhang, M., Lu, Z., and Zhang, A., (2024), Improving "
     "retrieval-augmented generation in medicine with iterative follow-up questions, arXiv "
     "preprint arXiv:2408.00727.", False),
    ("Zhou, Y., Liu, Z., Jin, J., Nie, J.-Y., and Dou, Z., (2024), Metacognitive "
     "retrieval-augmented large language models (MetaRAG), Proceedings of the ACM Web Conference "
     "(WWW).", True),
]
