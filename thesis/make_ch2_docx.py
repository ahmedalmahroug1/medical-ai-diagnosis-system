# -*- coding: utf-8 -*-
"""
thesis/make_ch2_docx.py
-----------------------
Chapter 2 (Literature Review) -> thesis/Chapter_2_Literature_Review.docx, Sabratha standard,
headings AUTO-NUMBERED (2.1, 2.1.1, ...), author-year citations, five embedded figures, single
comparison table. Run: python thesis/make_ch2_docx.py
"""
from __future__ import annotations
import os
from _thesis_style import ChapterDoc, CHK, NO, PART

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Chapter_2_Literature_Review.docx")

c = ChapterDoc(2, "LITERATURE REVIEW")

# 2.1 Introduction
c.h(2, "Introduction")
c.body("The rapid advancement of artificial intelligence has significantly influenced many "
       "fields, and particularly the healthcare sector. Recent developments have enabled the "
       "creation of intelligent systems capable of supporting medical professionals, assisting "
       "patients, and improving access to healthcare information. Among these developments, Large "
       "Language Models (LLMs) have emerged as powerful tools capable of understanding natural "
       "language and generating human-like responses.")
c.body("Despite their remarkable capabilities, the use of Large Language Models in medical "
       "applications remains challenging. Medical environments require a high degree of accuracy "
       "and reliability, whereas language models may generate incorrect or unsupported "
       "information, a phenomenon commonly known as hallucination. In addition, many existing "
       "systems rely on direct question-answer interactions without following a structured "
       "diagnostic process similar to the reasoning used by healthcare professionals.")
c.body("To overcome these limitations, researchers have proposed several approaches, including "
       "Retrieval-Augmented Generation (RAG), evidence verification techniques, advanced medical "
       "reasoning methods, conversational diagnostic systems, and multi-agent architectures. "
       "These approaches aim to improve the reliability of generated responses, enhance "
       "diagnostic reasoning, and support evidence-based decision-making.")
c.body("Given these challenges and developments, understanding the underlying concepts and "
       "technologies has become essential for designing reliable intelligent medical systems. "
       "Therefore, this chapter presents the theoretical foundations related to the proposed "
       "system. It reviews Large Language Models, Retrieval-Augmented Generation, evidence "
       "evaluation and verification techniques, medical reasoning approaches, conversational "
       "diagnostic systems, and multi-agent architectures. The chapter also examines relevant "
       "previous studies, analyzes their strengths and limitations, and identifies the research "
       "gaps that motivate the development of the proposed system.")

# 2.2 LLMs
c.h(2, "Large Language Models in the Medical Domain")
c.h(3, "Concept of Large Language Models")
c.body("Large Language Models (LLMs) are advanced artificial intelligence systems trained on "
       "massive text datasets to understand and generate human language. They can perform various "
       "Natural Language Processing tasks such as text generation, question answering, "
       "summarization, translation, and conversational interaction.")
c.body("The development of LLMs evolved through several stages. Early NLP systems relied on "
       "rule-based approaches, followed by statistical methods and machine learning techniques. "
       "However, these approaches faced limitations in understanding complex contextual "
       "relationships. The introduction of the Transformer architecture in 2017 (Vaswani et al., "
       "2017) significantly improved language understanding through the attention mechanism, "
       "enabling models to process text more efficiently and to capture long-range dependencies.")
c.body("Modern models such as GPT, PaLM, and LLaMA are built upon the Transformer architecture "
       "and have demonstrated strong performance across many domains, including healthcare. In "
       "medical applications, LLMs can support clinical documentation, medical question "
       "answering, and intelligent healthcare assistants, making them an important foundation for "
       "AI-driven medical systems.")

c.h(3, "Architecture and Working Mechanism")
c.body("Large Language Models are primarily based on the Transformer architecture, which has "
       "become the foundation of modern NLP systems. Introduced by Vaswani et al. (2017), the "
       "Transformer enables efficient processing of text sequences and captures contextual "
       "relationships between words more effectively than traditional recurrent neural networks.")
c.body("A key component of the Transformer is the self-attention mechanism. This mechanism allows "
       "the model to evaluate the importance of each token relative to other tokens in the "
       "sequence. By assigning attention weights to different words, the model can focus on the "
       "most relevant contextual information and capture long-range dependencies within text.")
c.body("Before processing text, the input undergoes tokenization, where the text is divided into "
       "smaller units called tokens. These tokens are converted into numerical representations "
       "through embedding layers, enabling the neural network to process linguistic information "
       "mathematically. During training, the model is exposed to large collections of textual "
       "data and learns language patterns, grammatical structures, and semantic relationships by "
       "predicting missing or subsequent tokens. Through repeated optimization of billions of "
       "parameters, the model gradually develops the ability to generate coherent and "
       "contextually appropriate responses.")
c.body("During inference, the model receives an input prompt, converts it into tokens, and "
       "processes it through multiple Transformer layers. Based on the learned probability "
       "distribution, it predicts the most likely next token; the generated token is then "
       "appended to the sequence, and the process is repeated until a complete response is "
       "produced. The integration of tokenization, embeddings, self-attention, large-scale "
       "training, and autoregressive generation enables LLMs to perform a wide variety of "
       "language understanding and generation tasks, making them the foundation of many modern AI "
       "applications, including intelligent assistants and healthcare-oriented language systems.")

c.h(3, "Applications of Large Language Models in Healthcare")
c.body("The remarkable capabilities of Large Language Models have led to their adoption in a wide "
       "range of healthcare applications. By leveraging their ability to understand and generate "
       "natural language, these models can assist healthcare professionals, support patients, and "
       "improve access to medical information. As a result, Large Language Models have become an "
       "important research area in medical artificial intelligence.")
c.body("One of the primary applications of Large Language Models is medical question answering. "
       "These systems can respond to medical inquiries by using knowledge acquired during "
       "training, offering rapid access to medical information for both healthcare professionals "
       "and patients. In addition, LLMs have been explored for clinical decision support, where "
       "they assist in analyzing clinical information and generating recommendations that may aid "
       "practitioners during the decision-making process. Large Language Models have also "
       "demonstrated promising performance in medical documentation tasks, such as generating "
       "clinical notes, summarizing patient records, and organizing medical information, thereby "
       "reducing administrative workload. Furthermore, their conversational capabilities have "
       "enabled the development of intelligent medical assistants that interact with patients "
       "using natural language to collect information, answer questions, and provide preliminary "
       "guidance.")
c.body("Several studies have investigated the use of Large Language Models in medical "
       "applications. Researchers at the Stanford Center for Research on Foundation Models, in "
       "collaboration with MosaicML, developed BioMedLM (Bolton et al., 2024), a "
       "2.7-billion-parameter biomedical language model trained on large collections of "
       "biomedical literature. The study demonstrated that training language models on "
       "specialized medical corpora can significantly improve performance in biomedical question "
       "answering, and highlighted the importance of incorporating domain-specific medical "
       "knowledge directly into the training process.")
c.body("Building upon this concept, Wu et al. (2023) developed PMC-LLaMA by adapting the LLaMA "
       "architecture to the biomedical domain through further training on millions of medical "
       "articles and scientific publications. The study demonstrated that open-source language "
       "models could be effectively specialized for healthcare applications while maintaining "
       "competitive performance across various biomedical tasks. However, like BioMedLM, "
       "PMC-LLaMA was evaluated mainly on static question-answering benchmarks rather than on an "
       "interactive diagnostic dialogue, and, as a purely parametric model, it cannot draw on "
       "evidence published after its training.")
c.body("A significant milestone was achieved with Med-PaLM, developed by researchers at Google "
       "Research (Singhal et al., 2023a). The system was specifically designed to evaluate the "
       "ability of Large Language Models to perform medical reasoning and to answer medical "
       "questions across a suite of medical question-answering benchmarks. Experimental results "
       "showed strong performance on medical examination-style questions and responses that were "
       "considered useful by healthcare professionals; however, the study also highlighted "
       "important challenges related to reliability, factual accuracy, and the potential "
       "generation of incorrect medical information.")
c.body("Despite the promising results demonstrated by these systems, their performance remains "
       "constrained by the knowledge encoded within their model parameters. Consequently, "
       "challenges such as outdated information, hallucinations, and limited access to newly "
       "published medical evidence continue to affect their reliability. These limitations "
       "motivated the development of alternative approaches that provide models with access to "
       "external knowledge sources, which are discussed in the following sections.")

c.h(3, "Customization Techniques")
c.body("Although Large Language Models possess extensive language understanding capabilities, "
       "their performance can vary significantly depending on the target domain and application. "
       "Consequently, several customization techniques have been developed to adapt these models "
       "to specific tasks and to improve their effectiveness in specialized environments such as "
       "healthcare. The most common approaches are Prompt Engineering, Fine-Tuning, and "
       "Retrieval-Augmented Generation (RAG), as illustrated in Figure 2-1.")
c.h(4, "Prompt Engineering")
c.body("Prompt Engineering is one of the simplest approaches for adapting Large Language Models "
       "to specific tasks. Instead of modifying the model itself, carefully designed instructions "
       "and examples are provided within the input prompt to guide the model toward the desired "
       "behavior. Its popularity stems from its simplicity and low computational cost, as it "
       "requires no additional training. However, its effectiveness is often limited by the "
       "knowledge already stored within the model, and prompt-based approaches may still produce "
       "inaccurate information, particularly in domains that demand high factual accuracy such as "
       "healthcare.")
c.h(4, "Fine-Tuning")
c.body("Fine-Tuning extends the capabilities of a pre-trained language model by training it on "
       "domain-specific data. Through this process, the model learns specialized terminology, "
       "concepts, and patterns associated with a particular field. The effectiveness of this "
       "approach has been demonstrated by models such as PMC-LLaMA (Wu et al., 2023), in which "
       "further training of the LLaMA architecture on millions of biomedical articles "
       "significantly improved performance on healthcare-related tasks. Despite these "
       "improvements, Fine-Tuning remains dependent on the knowledge available during training "
       "and cannot automatically incorporate newly published medical information.")
c.h(4, "Retrieval-Augmented Generation (RAG)")
c.body("To address the limitations of relying solely on internal model knowledge, researchers "
       "introduced Retrieval-Augmented Generation (RAG) (Lewis et al., 2020). Unlike Prompt "
       "Engineering and Fine-Tuning, which primarily depend on knowledge encoded within model "
       "parameters, RAG enables language models to access external information sources during "
       "inference. Relevant documents are first retrieved from external knowledge sources and "
       "then provided to the language model as additional context before a response is generated, "
       "allowing the model to use up-to-date information, reduce hallucinations, and produce "
       "responses supported by external evidence.")
c.body("The progression from Prompt Engineering to Fine-Tuning and subsequently to "
       "Retrieval-Augmented Generation reflects a continuous effort to improve the accuracy, "
       "reliability, and adaptability of Large Language Models. Among these approaches, RAG has "
       "gained particular attention in healthcare because it combines the language understanding "
       "capabilities of LLMs with access to external medical knowledge. Therefore, the next "
       "section examines Retrieval-Augmented Generation in greater detail.")
c.figure("fig2_1_customization.png", 1, "Evolution of LLM customization techniques.", width_cm=9.0)

c.h(3, "Advantages of Medical Large Language Models")
c.body("Medical Large Language Models offer several advantages that make them valuable tools in "
       "healthcare applications. Their ability to understand and generate natural language enables "
       "effective communication with both patients and healthcare professionals. In addition, "
       "these models can process and summarize large volumes of medical information within a short "
       "period of time, facilitating access to relevant knowledge and supporting clinical "
       "decision-making. They can further assist in medical question answering, clinical "
       "documentation, and patient interaction, and can be adapted to specialized medical domains "
       "through techniques such as Fine-Tuning and Retrieval-Augmented Generation. These "
       "capabilities have contributed to the growing adoption of LLMs in intelligent medical "
       "systems.")

c.h(3, "Current Challenges")
c.body("Despite their promising capabilities, Large Language Models still face several challenges "
       "that limit their reliability in healthcare environments.")
c.h(4, "Hallucination")
c.body("Hallucination refers to the generation of information that appears plausible but is "
       "factually incorrect or unsupported by reliable sources. In medical applications, "
       "hallucinations can lead to inaccurate recommendations or misleading information, which may "
       "negatively affect patient safety. Consequently, reducing hallucinations has become a "
       "major research focus in medical artificial intelligence.")
c.h(4, "Knowledge Limitations")
c.body("Although Large Language Models are trained on massive datasets, their knowledge is "
       "limited to the information available during training. As a result, they may lack access "
       "to newly published medical evidence, updated clinical guidelines, or recent research "
       "findings, which reduces their effectiveness in rapidly evolving medical domains.")
c.h(4, "Reliability Issues")
c.body("Reliability remains another significant challenge. Medical applications require highly "
       "accurate and trustworthy information, whereas language models may occasionally generate "
       "uncertain or inconsistent responses. Relying solely on model-generated outputs without "
       "verification may therefore be inappropriate in critical healthcare scenarios (Balogh et "
       "al., 2015). This "
       "challenge has motivated researchers to develop approaches that incorporate external "
       "knowledge sources and verification mechanisms.")

c.h(3, "Section Summary")
c.body("This section introduced Large Language Models and discussed their architecture, "
       "applications, customization techniques, advantages, and current limitations. While LLMs "
       "have demonstrated significant potential in healthcare applications, challenges such as "
       "hallucinations, knowledge limitations, and reliability concerns continue to restrict "
       "their use in high-stakes medical environments. These limitations motivated the "
       "development of Retrieval-Augmented Generation systems, which provide access to external "
       "knowledge sources and are discussed in the following section.")

# 2.3 RAG
c.h(2, "Retrieval-Augmented Generation for Medical AI")
c.h(3, "Concept of Retrieval-Augmented Generation")
c.body("Although Large Language Models have demonstrated remarkable capabilities in understanding "
       "and generating natural language, they remain limited by the knowledge encoded within "
       "their parameters. Since this knowledge is acquired during training, models may generate "
       "outdated information or fail to incorporate newly published medical evidence. To address "
       "these limitations, Lewis et al. (2020) introduced Retrieval-Augmented Generation (RAG), a "
       "framework that combines information retrieval techniques with language generation models.")
c.body("The fundamental idea behind RAG is to retrieve relevant documents from external knowledge "
       "sources before generating a response. By providing the language model with additional "
       "contextual information, RAG enables access to up-to-date knowledge and reduces dependence "
       "on the model's internal memory. Consequently, RAG has become one of the most widely "
       "adopted approaches for improving the reliability and factual accuracy of Large Language "
       "Models.")

c.h(3, "Components of RAG Systems")
c.body("A typical RAG system consists of three main components: a retriever, a knowledge source, "
       "and a generator. The retriever is responsible for searching external databases and "
       "identifying documents relevant to the user's query; these documents may originate from "
       "medical literature, clinical guidelines, scientific publications, or specialized "
       "healthcare databases. The retrieved information is then provided to the generator, which "
       "is usually a Large Language Model. The model combines the retrieved evidence with its "
       "existing knowledge to generate the final response. This architecture, illustrated in "
       "Figure 2-2, enables the system to incorporate external information during inference, "
       "thereby improving the quality and relevance of generated answers.")
c.figure("fig2_2_rag_arch.png", 2, "General architecture of Retrieval-Augmented Generation.",
         width_cm=11.0)

c.h(3, "Medical Applications of RAG")
c.body("The integration of Retrieval-Augmented Generation into healthcare systems has "
       "significantly improved the ability of Large Language Models to provide evidence-based "
       "responses. By retrieving relevant information from trusted medical sources before "
       "generating an answer, RAG systems can support clinical decision-making, improve access to "
       "medical knowledge, and reduce dependence on information stored solely within model "
       "parameters.")
c.body("One notable example is i-MedRAG (Xiong et al., 2024), a medical Retrieval-Augmented "
       "Generation framework designed to improve evidence-based medical question answering "
       "through iterative retrieval and reasoning. Unlike traditional RAG systems that perform a "
       "single retrieval step, i-MedRAG generates iterative follow-up questions, repeatedly "
       "retrieving relevant information and refining the response throughout the reasoning "
       "process. This approach enables the system to access more comprehensive medical evidence "
       "and improves the quality of responses, particularly for complex clinical questions. Its "
       "iterative retrieval, however, multiplies the number of model and search calls per query, "
       "raising latency and cost, and it targets question answering rather than a structured "
       "patient interview.")
c.body("Researchers have also focused on improving retrieval quality. One example is RAG-Fusion "
       "(Rackauckas, 2024), which generates multiple search queries from a single user request "
       "and combines the retrieved results, using rank fusion, before passing them to the "
       "language model. This approach increases retrieval coverage, improves document diversity, "
       "and reduces the likelihood of missing important information, allowing the system to "
       "provide more complete and informative responses.")
c.body("The application of RAG in healthcare has therefore demonstrated significant improvements "
       "in information accessibility and response quality. However, retrieving documents alone "
       "does not guarantee that the generated response is accurate or supported by the strongest "
       "available evidence. Consequently, researchers have increasingly focused on methods for "
       "evaluating and verifying retrieved information before it is incorporated into the "
       "response.")

c.h(3, "Evidence Ranking and Verification")
c.body("The reliability of a RAG system depends not only on its ability to retrieve information "
       "but also on its ability to determine which evidence should be trusted. Medical knowledge "
       "sources often contain documents with varying levels of quality, relevance, and "
       "reliability, making evidence evaluation an essential component of modern medical AI "
       "systems.")
c.body("To address this challenge, MetaRAG (Zhou et al., 2024) introduces an additional reasoning "
       "stage between retrieval and generation. Instead of directly passing retrieved documents "
       "to the language model, the system evaluates the retrieved evidence, analyzes its "
       "relevance, and performs additional reasoning before generating a response. This approach "
       "improves response consistency and reduces the influence of irrelevant or low-quality "
       "information.")
c.body("Another important development is Self-RAG (Asai et al., 2024), which extends traditional "
       "Retrieval-Augmented Generation by incorporating self-reflection and self-critique "
       "mechanisms. After retrieving information and generating an initial response, the model "
       "evaluates its own output and determines whether additional retrieval or refinement is "
       "required. This process improves response reliability and helps reduce hallucinations by "
       "encouraging the model to verify the adequacy of the retrieved evidence before producing "
       "the final answer. These verification gains, however, come at the cost of additional "
       "inference-time reasoning, and both MetaRAG and Self-RAG were developed and evaluated on "
       "general-domain question answering rather than on a multi-turn clinical interview. The "
       "progression of these medical RAG systems is summarized in "
       "Figure 2-3.")
c.body("Evidence ranking and verification are particularly important in healthcare applications, "
       "where incorrect or unsupported information may have serious consequences. Therefore, "
       "modern medical RAG systems increasingly combine retrieval, reasoning, self-evaluation, "
       "and verification mechanisms to ensure that generated responses are supported by reliable "
       "medical knowledge.")
c.figure("fig2_3_medical_rag.png", 3, "Evolution of medical RAG systems.", width_cm=11.5)

c.h(3, "Advantages of RAG")
c.body("Retrieval-Augmented Generation offers several advantages compared with conventional Large "
       "Language Models. First, it enables access to external and up-to-date knowledge sources "
       "without requiring model retraining. Second, it reduces hallucinations by grounding "
       "responses in retrieved evidence. Third, it improves transparency by allowing generated "
       "responses to be linked to supporting documents. These advantages make RAG particularly "
       "suitable for healthcare applications, where accuracy and reliability are critical.")

c.h(3, "Challenges of RAG")
c.body("Despite its benefits, RAG still faces several challenges. The quality of generated "
       "responses depends heavily on retrieval performance, and irrelevant documents may "
       "negatively affect the final output. In addition, conflicting evidence from multiple "
       "sources can complicate decision-making. Another challenge is the increased computational "
       "cost and response latency associated with document retrieval and processing. These "
       "limitations continue to motivate research into more efficient and reliable RAG "
       "architectures.")

c.h(3, "Section Summary")
c.body("This section introduced Retrieval-Augmented Generation as an approach for overcoming the "
       "knowledge limitations of Large Language Models. The architecture, components, and medical "
       "applications of RAG were discussed, along with recent developments in evidence ranking "
       "and verification. Although RAG significantly improves access to external knowledge and "
       "reduces hallucinations, challenges related to retrieval quality, evidence evaluation, and "
       "computational efficiency remain active research areas. These developments provide the "
       "foundation for more advanced medical reasoning systems, which are discussed in the next "
       "section.")

# 2.4 Medical Reasoning
c.h(2, "Medical Reasoning and Conversational Diagnosis")
c.h(3, "Clinical Reasoning")
c.body("Clinical reasoning is the cognitive process through which healthcare professionals "
       "collect, analyze, and interpret clinical information to reach diagnostic and therapeutic "
       "decisions. This process involves integrating patient symptoms, medical history, physical "
       "examination findings, and diagnostic evidence to identify potential health conditions, "
       "and is essential for accurate diagnosis and appropriate treatment planning (Elstein et "
       "al., 1978; Norman, 2005). With the "
       "emergence of Large Language Models, researchers have explored the ability of AI systems "
       "to perform clinical reasoning tasks. Med-PaLM 2 (Singhal et al., 2023b) demonstrated "
       "promising capabilities in understanding medical information, answering clinical questions, "
       "and supporting medical decision-making, showing that advanced language models can perform "
       "reasoning tasks that resemble aspects of human clinical thinking, although challenges "
       "related to reliability and factual accuracy remain.")

c.h(3, "Differential Diagnosis")
c.body("Differential diagnosis is a systematic process used to distinguish between multiple "
       "diseases that may produce similar symptoms. Rather than immediately selecting a single "
       "diagnosis, clinicians generate a list of possible conditions and gradually eliminate less "
       "likely alternatives as additional information becomes available. This process plays a "
       "critical role in reducing diagnostic errors and improving patient safety (Kassirer, 1989; "
       "Graber et al., 2005). In intelligent "
       "medical systems, differential diagnosis mechanisms allow the system to consider multiple "
       "hypotheses simultaneously before recommending a final conclusion or requesting additional "
       "evidence.")

c.h(3, "Hypothesis-Based Reasoning")
c.body("Hypothesis-based reasoning is a diagnostic strategy in which potential explanations for a "
       "patient's symptoms are generated at an early stage of the consultation. These hypotheses "
       "guide subsequent information-gathering activities and help determine which questions "
       "should be asked and which tests should be recommended. As new information becomes "
       "available, hypotheses are continuously evaluated, refined, or discarded. This iterative "
       "process enables more efficient diagnosis by focusing on the most relevant information and "
       "reducing unnecessary investigations, and is widely regarded as one of the fundamental "
       "principles of clinical decision-making (Elstein et al., 1978; Kassirer, 1989).")

c.h(3, "Question Planning")
c.body("Question planning refers to the process of selecting the most informative question to ask "
       "during a medical interview. The objective is to obtain information that maximally reduces "
       "diagnostic uncertainty and helps differentiate between competing hypotheses. Recent "
       "advances in medical AI have enabled conversational systems to dynamically select "
       "questions based on previous patient responses. By prioritizing high-value questions, "
       "these systems can gather clinically relevant information more efficiently and improve "
       "diagnostic accuracy.")

c.h(3, "Conversational Diagnosis")
c.body("Conversational diagnosis involves conducting an interactive dialogue with a patient in "
       "order to collect symptoms, clarify medical information, and support diagnostic reasoning. "
       "Unlike traditional question-answering systems, conversational diagnostic systems "
       "continuously adapt their questions according to the patient's responses, as illustrated "
       "in Figure 2-4. A significant advancement in this area was achieved through AMIE "
       "(Articulate Medical Intelligence Explorer), developed by researchers at Google DeepMind "
       "(Tu et al., 2024). AMIE was designed to conduct diagnostic conversations with patients "
       "using natural language while progressively gathering information and refining diagnostic "
       "hypotheses, and was optimized through large-scale simulated dialogues. The study "
       "demonstrated the potential of conversational AI systems to support medical interviews and "
       "clinical information collection. AMIE, however, is a single large language model rather "
       "than a modular, verifiable pipeline: it does not ground its conclusions in externally "
       "retrieved and appraised evidence, was evaluated on text-based consultations with simulated "
       "patients in English, and does not separate the patient-facing conversation from the "
       "underlying clinical reasoning.")
c.figure("fig2_4_conversational.png", 4, "Conversational diagnostic process (iterative loop).",
         width_cm=11.5)

c.h(3, "Diagnostic Test Recommendation")
c.body("In many medical scenarios, symptoms alone are insufficient to establish a definitive "
       "diagnosis. Consequently, clinicians often rely on laboratory tests, imaging procedures, "
       "or additional examinations to confirm or reject diagnostic hypotheses. Intelligent "
       "medical systems can assist in this process by identifying information gaps and "
       "recommending appropriate diagnostic tests. The selection of tests is typically guided by "
       "the current set of diagnostic hypotheses and the expected clinical value of each "
       "investigation (Sox et al., 2013).")

c.h(3, "Challenges")
c.body("Despite recent advances, medical reasoning systems continue to face several challenges. "
       "First, accurately modeling human clinical reasoning remains difficult due to the "
       "complexity of medical decision-making. Second, diagnostic uncertainty is common, "
       "particularly when symptoms overlap across multiple diseases. Third, language models may "
       "generate incorrect assumptions or overlook important clinical evidence, potentially "
       "leading to inaccurate conclusions. MedPrompt (Nori et al., 2023) demonstrated that "
       "reasoning performance can be improved through advanced prompting strategies, while "
       "Med-PaLM 2 (Singhal et al., 2023b) highlighted the potential of large language models in "
       "medical reasoning tasks. Nevertheless, ensuring reliability, transparency, and safety "
       "remains a major challenge for healthcare-oriented AI systems.")

c.h(3, "Section Summary")
c.body("This section discussed the principles of medical reasoning and conversational diagnosis, "
       "including clinical reasoning, differential diagnosis, hypothesis-based reasoning, question "
       "planning, and diagnostic test recommendation. It also reviewed recent developments such "
       "as Med-PaLM 2, MedPrompt, and AMIE, which demonstrate the growing capabilities of AI "
       "systems in medical reasoning tasks. Despite these advances, challenges related to "
       "diagnostic uncertainty, reasoning reliability, and patient safety continue to motivate "
       "ongoing research in intelligent healthcare systems.")

# 2.5 Multi-Agent
c.h(2, "Multi-Agent Systems in Medical AI")
c.h(3, "Intelligent Agents")
c.body("An intelligent agent is a software entity capable of perceiving its environment, "
       "processing information, making decisions, and performing actions to achieve specific "
       "objectives. Recent advances in Large Language Models have enabled the development of "
       "language-based agents capable of reasoning, planning, information retrieval, and task "
       "execution through natural language interactions. In healthcare applications, intelligent "
       "agents can support a wide range of activities, including medical information retrieval, "
       "clinical decision support, diagnostic assistance, and patient communication. By assigning "
       "specialized responsibilities to different agents, complex healthcare tasks can be "
       "decomposed into smaller and more manageable components.")

c.h(3, "Multi-Agent Systems")
c.body("A Multi-Agent System (MAS) consists of multiple intelligent agents that collaborate to "
       "solve problems that may be difficult for a single agent to handle effectively. Each agent "
       "is typically assigned a specific role and communicates with other agents to exchange "
       "information and coordinate actions. The use of multiple agents offers several advantages "
       "over single-model systems: rather than relying on a single reasoning process, different "
       "agents can contribute complementary perspectives, enabling more comprehensive analysis "
       "and decision-making. This collaborative approach is particularly valuable in healthcare, "
       "where decisions often require the integration of multiple sources of information and "
       "expertise. The distinction between single-agent and multi-agent architectures is "
       "illustrated in Figure 2-5.")
c.figure("fig2_5_agents.png", 5, "Single-agent versus multi-agent architectures.", width_cm=14.0)

c.h(3, "Medical Applications of Multi-Agent Systems")
c.body("The application of Multi-Agent Systems in healthcare has attracted increasing research "
       "attention. One notable example is MedAgents (Tang et al., 2024), which employs multiple "
       "language-model agents that collaborate through role-playing discussion and information "
       "exchange to solve medical reasoning tasks. Instead of generating a single response "
       "directly, the agents evaluate different perspectives and collectively determine the most "
       "appropriate answer, a process shown to improve performance on several medical benchmark "
       "tasks.")
c.body("Another significant contribution is AI Hospital (Fan et al., 2025), which simulates a "
       "medical environment through the interaction of multiple specialized agents, including "
       "agents representing doctors, patients, examiners, and supervising physicians. Through "
       "coordinated interactions, the system models clinical workflows more realistically than "
       "traditional question-answering systems and demonstrates the potential of multi-agent "
       "architectures in healthcare scenarios.")
c.body("Recent studies have also explored conversational collaboration among agents for "
       "diagnostic support. The Multi-Agent Conversation (MAC) framework (Chen et al., 2025), "
       "inspired by clinical multidisciplinary-team discussions, introduces structured "
       "communication between multiple agents during clinical reasoning and diagnosis. By "
       "allowing agents to exchange observations and evaluate alternative conclusions, and "
       "evaluated on a set of rare-disease cases, the framework improved diagnostic performance "
       "over single-model baselines and supported more robust decision-making. Across these "
       "multi-agent systems, however, the collaboration is confined to reasoning: they neither "
       "retrieve and appraise external evidence nor conduct a structured bilingual patient "
       "interview, and the additional agents increase computational cost and latency.")

c.h(3, "Architectural Complexity")
c.body("Despite their advantages, Multi-Agent Systems introduce additional architectural "
       "complexity. Unlike single-model systems, multi-agent architectures require mechanisms for "
       "agent coordination, communication, task allocation, and information sharing. As the "
       "number of agents increases, managing interactions becomes increasingly challenging: "
       "developers must determine how agents exchange information, how conflicts are resolved, and "
       "how final decisions are produced. Furthermore, multi-agent architectures often require "
       "additional computational resources because multiple agents may perform reasoning "
       "simultaneously, which can increase system latency and operational cost compared with "
       "simpler architectures.")

c.h(3, "Advantages and Challenges")
c.body("Multi-Agent Systems offer several important advantages in medical AI applications. First, "
       "they enable task specialization, allowing different agents to focus on specific "
       "responsibilities such as reasoning, retrieval, verification, or communication. Second, "
       "collaboration among agents can improve decision quality by incorporating multiple "
       "perspectives during problem solving. Third, the modular nature of multi-agent "
       "architectures can facilitate future system expansion and maintenance. However, several "
       "challenges remain: coordinating multiple agents can be difficult, particularly when "
       "agents generate conflicting conclusions; architectural complexity increases as additional "
       "agents are introduced, making debugging and maintenance more challenging; and the "
       "computational cost of running multiple agents may affect efficiency and response time. "
       "These challenges are especially relevant in healthcare, where reliability, transparency, "
       "and timely responses are essential.")

c.h(3, "Section Summary")
c.body("This section introduced the concepts of intelligent agents and Multi-Agent Systems and "
       "discussed their growing role in healthcare applications. Recent studies such as "
       "MedAgents, AI Hospital, and the Multi-Agent Conversation framework demonstrate the "
       "potential of collaborative agent architectures to improve medical reasoning and "
       "diagnostic support. Despite these benefits, challenges related to coordination, "
       "computational cost, and architectural complexity remain active research areas, making the "
       "design of efficient and maintainable multi-agent medical systems an important research "
       "direction.")

# 2.6 Comparative Analysis
c.h(2, "Comparative Analysis and Research Gap")
c.h(3, "Comparative Analysis of Related Studies")
c.body("Recent advances in medical artificial intelligence have led to the development of "
       "numerous systems based on Large Language Models, Retrieval-Augmented Generation, medical "
       "reasoning techniques, and multi-agent architectures. Although these studies have achieved "
       "significant progress, they differ considerably in their objectives, capabilities, and "
       "architectural designs.")
c.body("Medical language models such as Med-PaLM (Singhal et al., 2023a), BioMedLM (Bolton et "
       "al., 2024), and PMC-LLaMA (Wu et al., 2023) have demonstrated strong capabilities in "
       "understanding and generating medical content, but they depend primarily on knowledge "
       "acquired during training and may suffer from knowledge limitations and hallucinations. To "
       "address these limitations, Retrieval-Augmented Generation approaches such as RAG (Lewis "
       "et al., 2020), RAG-Fusion (Rackauckas, 2024), MetaRAG (Zhou et al., 2024), Self-RAG (Asai "
       "et al., 2024), and i-MedRAG (Xiong et al., 2024) introduced mechanisms for retrieving "
       "external medical knowledge during response generation, improving factual accuracy and "
       "access to updated information while remaining dependent on retrieval quality and evidence "
       "selection. In parallel, medical reasoning systems such as Med-PaLM 2 (Singhal et al., "
       "2023b), MedPrompt (Nori et al., 2023), and AMIE (Tu et al., 2024) demonstrated "
       "substantial improvements in clinical reasoning, medical question answering, and "
       "conversational diagnosis. More recently, multi-agent architectures such as MedAgents "
       "(Tang et al., 2024), AI Hospital (Fan et al., 2025), and the Multi-Agent Conversation "
       "framework (Chen et al., 2025) explored collaborative reasoning among multiple specialized "
       "agents to improve decision-making and diagnostic performance.")
c.body("Table 2-1 summarizes the reviewed studies according to six capabilities relevant to the "
       "proposed system: the use of Large Language Models, Retrieval-Augmented Generation, "
       "medical reasoning, conversational diagnosis, multi-agent collaboration, and evidence "
       "verification.")

c.table(1, "Comparison of related studies.",
        ["Study", "LLM", "RAG", "Medical Reasoning", "Conversational Diagnosis",
         "Multi-Agent", "Evidence Verification"],
        [
            ["Med-PaLM", CHK, NO, CHK, NO, NO, NO],
            ["BioMedLM", CHK, NO, NO, NO, NO, NO],
            ["PMC-LLaMA", CHK, NO, NO, NO, NO, NO],
            ["RAG (Lewis et al.)", CHK, CHK, NO, NO, NO, NO],
            ["RAG-Fusion", CHK, CHK, NO, NO, NO, NO],
            ["MetaRAG", CHK, CHK, CHK, NO, NO, PART],
            ["Self-RAG", CHK, CHK, CHK, NO, NO, CHK],
            ["i-MedRAG", CHK, CHK, CHK, NO, NO, CHK],
            ["Med-PaLM 2", CHK, NO, CHK, NO, NO, NO],
            ["MedPrompt", CHK, NO, CHK, NO, NO, NO],
            ["AMIE", CHK, NO, CHK, CHK, NO, NO],
            ["MedAgents", CHK, NO, CHK, NO, CHK, NO],
            ["AI Hospital", CHK, NO, CHK, CHK, CHK, NO],
            ["MAC framework", CHK, NO, CHK, PART, CHK, NO],
        ],
        [3.3, 1.3, 1.3, 2.3, 2.5, 1.6, 2.3],
        body_size=8.5, hdr_size=8.5)

c.h(3, "Strengths and Limitations of Existing Studies")
c.body("The reviewed studies demonstrate several important strengths. Large Language Models "
       "provide advanced natural language understanding and medical knowledge representation. "
       "RAG-based systems improve access to external evidence and reduce reliance on static model "
       "knowledge. Medical reasoning systems enhance diagnostic support through structured "
       "reasoning processes, while multi-agent architectures enable task specialization and "
       "collaborative decision-making.")
c.body("Despite these strengths, several limitations remain. Most existing systems focus on a "
       "limited subset of capabilities rather than providing an integrated solution: some "
       "emphasize knowledge retrieval without advanced reasoning, while others provide reasoning "
       "capabilities without robust evidence verification. Furthermore, multi-agent architectures "
       "often increase architectural complexity and computational cost. Multilingual support also "
       "remains limited in many healthcare AI systems, which are predominantly designed and "
       "evaluated in English.")

c.h(3, "Research Gap")
c.body("The literature review reveals several important gaps in current medical AI research. "
       "Although significant progress has been achieved in individual areas such as medical "
       "language modeling, retrieval-augmented generation, medical reasoning, and multi-agent "
       "systems, few solutions integrate these capabilities within a unified architecture. Many "
       "existing systems focus on either knowledge retrieval or reasoning but rarely combine both "
       "with evidence verification and a structured, interactive diagnostic workflow. "
       "Architectural complexity also remains a major challenge, particularly when multiple "
       "specialized components must coordinate efficiently. A further notable gap is the limited "
       "support for multilingual healthcare environments, where patients and healthcare "
       "professionals may communicate in different languages. These limitations are concrete "
       "rather than abstract: AMIE (Tu et al., 2024) conducts a strong interview but does not "
       "ground its conclusions in retrieved, appraised evidence; retrieval systems such as "
       "Self-RAG (Asai et al., 2024) and i-MedRAG (Xiong et al., 2024) retrieve and verify "
       "evidence but do not run a structured multi-turn diagnostic interview; and multi-agent "
       "systems such as MedAgents (Tang et al., 2024) and AI Hospital (Fan et al., 2025) "
       "coordinate reasoning but neither retrieve external evidence nor separate the "
       "patient-facing conversation from the clinical reasoning. No reviewed system combines all "
       "of these within one architecture, and none targets bilingual Arabic-English interaction. "
       "These gaps are summarized in "
       "Table 2-2.")

c.table(2, "Identified research gaps.",
        ["Research Area", "Current Limitation"],
        [
            ["Medical LLMs", "Dependence on parametric knowledge"],
            ["RAG systems", "Retrieval quality and evidence selection"],
            ["Medical reasoning", "Diagnostic uncertainty"],
            ["Conversational diagnosis", "Limited integration with external evidence"],
            ["Multi-agent systems", "Architectural complexity"],
            ["Medical AI platforms", "Lack of unified architectures"],
            ["Multilingual support", "Limited support beyond English"],
        ],
        [5.6, 9.2],
        body_size=11, hdr_size=11, center_data_from=99)

c.h(3, "Position of the Proposed System")
c.body("The proposed system addresses the identified limitations by integrating multiple "
       "complementary technologies within a unified, extensible architecture. The system combines "
       "Large Language Models, Retrieval-Augmented Generation, evidence ranking and verification, "
       "medical reasoning, and conversational diagnosis. Rather than relying on a single "
       "monolithic model, it separates the patient-facing conversation from the medical "
       "reasoning: a conversational agent owns the bilingual (Arabic and English) interview and "
       "information gathering, while a dedicated reasoning engine performs the clinical reasoning "
       "and produces the working diagnosis. This separation directly targets the integration and "
       "multilingual gaps identified above.")
c.body("The proposed architecture follows a structured diagnostic workflow consisting of clinical "
       "understanding, hypothesis generation, question planning, iterative patient interviewing, "
       "differential diagnosis, test recommendation, evidence retrieval, evidence verification, "
       "and report generation. A bilingual interaction layer supports multilingual communication "
       "while preserving the quality of the underlying medical reasoning. The capabilities of the "
       "proposed system are compared with those of existing studies in Table 2-3.")

c.table(3, "Comparison between existing studies and the proposed system.",
        ["Capability", "Existing Studies", "Proposed System"],
        [
            ["Large Language Models", CHK, CHK],
            ["Medical Reasoning", PART, CHK],
            ["Hypothesis Generation", "Limited", CHK],
            ["Question Planning", "Limited", CHK],
            ["Differential Diagnosis", "Limited", CHK],
            ["Test Recommendation", "Limited", CHK],
            ["Conversational Diagnosis", "Some studies", CHK],
            ["Retrieval-Augmented Generation", "Some studies", CHK],
            ["Evidence Verification", "Some studies", CHK],
            ["Conversation / Reasoning Separation", "Limited", CHK],
            ["Multilingual Support (Arabic / English)", "Limited", CHK],
        ],
        [7.4, 3.8, 3.8],
        body_size=10.5, hdr_size=10.5, center_data_from=1)
c.body("By combining these capabilities within a single framework, the proposed system seeks to "
       "improve diagnostic support, enhance evidence reliability, support bilingual interaction, "
       "and overcome several limitations identified in existing medical AI systems.")

c.h(3, "Section Summary")
c.body("This section presented a comparative analysis of the studies reviewed throughout the "
       "chapter and identified the major research gaps in current medical AI systems. Although "
       "previous studies have achieved significant progress in medical language models, "
       "Retrieval-Augmented Generation, medical reasoning, and multi-agent architectures, "
       "important challenges remain regarding system integration, evidence verification, "
       "architectural complexity, and multilingual support. These limitations motivate the "
       "development of the proposed system and provide the foundation for the methodology "
       "presented in the following chapter.")

c.save(OUT)
print("wrote", OUT)
