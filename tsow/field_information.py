"""
FIELD INFORMATION v4 - single source of truth for the 17 TSOW fields.

What this file drives
  * the field guide that is rendered into the LLM prompt (compact or full profile)
  * the JSON schema the model must follow (constrained decoding)
  * the UI sections, and which fields Python (not the LLM) owns

What was removed compared with v3: company-specific examples (a small model copies them),
rules duplicated in the system prompt, parent sections/output schema/formatting examples
(these are code concerns, not model instructions), and the research-notes docstring.

Per-field keys
  key, label, section
  owner      : "llm" (asked from the model) or "python" (found by code)
  aliases    : label variants seen in questionnaires (used ONLY for the questionnaire module)
  definition : one sentence
  rules      : short, positive instructions (compact + full)
  avoid      : things to leave out (full profile only)
  format     : answer shape
  example    : generic, fictional ("Acme" style) - never a real engagement
"""

SECTIONS = {
    "Engagement overview": ["company_name", "product_name", "bu", "value_proposition", "use_case"],
    "Key contacts": ["intel_contact", "isv_contact", "crm_contact"],
    "Targeted AI approach": ["ai_workload", "models", "model_optimizations",
                             "intel_software_stack", "os", "intel_target_hardware"],
    "Performance and delivery": ["performance_metrics", "success_criteria", "dependencies"],
}

FIELD_INFORMATION = [
    {
        "key": "company_name", "label": "Company Name", "owner": "llm",
        "aliases": ["Company", "Organization", "ISV Name", "Partner Name", "Customer"],
        "definition": "The external company (ISV) whose product is being optimised with Intel.",
        "rules": [
            "Use the ISV's official name as written; keep a stated abbreviation.",
            "If several companies appear, choose the ISV whose solution is in scope.",
        ],
        "avoid": ["Intel", "the product or model name", "an end customer (unless it is the ISV itself)",
                  "a name guessed from an e-mail domain"],
        "format": "Name only, one line.",
        "example": "Acme Analytics",
    },
    {
        "key": "product_name", "label": "Product Name", "owner": "llm",
        "aliases": ["Product", "Solution Name", "Application Name", "Platform Name"],
        "definition": "The named product, platform or solution being optimised.",
        "rules": [
            "Use the stated product name only; never build a name from a description.",
            "Leave empty if no product name is stated.",
        ],
        "avoid": ["company name", "model name", "framework or serving engine", "a URL"],
        "format": "Name only, one line.",
        "example": "Acme Vision Agent",
    },
    {
        "key": "bu", "label": "BU", "owner": "llm",
        "aliases": ["Business Unit", "Intel BU", "Cloud/Edge", "Deployment Segment"],
        "definition": "Intel business unit for the engagement: Cloud or Edge.",
        "rules": [
            "An explicitly stated Intel BU always wins.",
            "Otherwise infer from deployment: cloud-hosted -> Cloud; customer-owned/on-premises servers, industrial systems, local devices or client PCs -> Edge.",
            "Answer 'Cloud, Edge' only if both deployments are genuinely in scope.",
        ],
        "avoid": ["industry vertical", "customer's internal department"],
        "format": "Cloud | Edge | Cloud, Edge",
        "example": "Edge",
    },
    {
        "key": "intel_contact", "label": "Intel Contact", "owner": "llm",
        "aliases": ["Intel Team", "IEM", "TSE", "Intel Participants"],
        "definition": "Named Intel employees in the engagement.",
        "rules": [
            "Include only people the document clearly identifies as Intel (stated affiliation or Intel role such as IEM or TSE).",
            "Add the role in parentheses when stated.",
        ],
        "avoid": ["ISV/client people", "speakers with unclear affiliation", "an employer guessed from a first name"],
        "format": "Array of people; each item: Name (Role)",
        "example": "- Jane Doe (TSE)",
    },
    {
        "key": "isv_contact", "label": "ISV Contact", "owner": "llm",
        "aliases": ["Partner Contacts", "Customer Contacts", "Client Participants", "Company Contacts"],
        "definition": "Named people from the ISV company.",
        "rules": [
            "Include only people clearly identified as ISV/company staff; keep title or role in parentheses.",
            "A speaker is not ISV staff just because they are not from Intel.",
        ],
        "avoid": ["Intel people", "unidentified speakers"],
        "format": "Array of people; each item: Name (Title)",
        "example": "- John Roe (Head of Data Science)",
    },
    {
        "key": "crm_contact", "label": "CRM Contact", "owner": "python",
        "aliases": ["CRM Contact ID", "Salesforce Contact ID", "Contact ID"],
        "definition": "Salesforce Contact record ID or Contact record URL. Found by Python, not by the model.",
        "rules": [], "avoid": ["Opportunity IDs", "Account IDs", "Lead IDs"], "format": "15- or 18-character Contact ID, or Contact URL.", "example": "003XXXXXXXXXXXXXXX",
    },
    {
        "key": "value_proposition", "label": "Value Proposition", "owner": "llm",
        "aliases": ["Business Value", "Business Benefits", "Engagement Rationale", "Why Intel"],
        "definition": "Why this engagement matters: the problem solved, the benefit, and why Intel's platform or collaboration is relevant.",
        "rules": [
            "Use only what the document states; do not add revenue, adoption or market claims.",
            "Keep possible outcomes conditional ('could', 'potential') when they are opportunities, not commitments.",
            "Add an Intel benefit only if the document supports one.",
        ],
        "avoid": ["company history", "unrelated roadmap"],
        "format": "One short paragraph (2-4 sentences) or 2-4 short '- ' bullets when there are distinct points.",
        "example": "Acme's vision agent reduces manual monitoring. Optimising it on Intel Xeon could enable lower-cost on-premises deployment.",
    },
    {
        "key": "use_case", "label": "Use Case", "owner": "llm",
        "aliases": ["Application", "AI Use Case", "Target Application", "Business Use Case"],
        "definition": "What the product does in practice: application domain and the distinct AI tasks.",
        "rules": [
            "Use short action phrases (detection, tracking, summarisation, prediction, search...).",
            "If several use cases are listed but one is chosen as the focus, give the chosen one.",
        ],
        "avoid": ["company background", "optimisation activity itself", "hardware availability"],
        "format": "Array of short phrases; one item per independent use case.",
        "example": "- Real-time traffic incident detection\n- Natural-language video search",
    },
    {
        "key": "ai_workload", "label": "AI Workload", "owner": "llm",
        "aliases": ["Model Type", "AI Domain", "Workload", "AI Approach"],
        "definition": "High-level AI categories of the solution.",
        "rules": [
            "Pick from: CV, NLP, LLM, GenAI, VLM, GNN, RecSys, Speech, Time-series, Multimodal.",
            "Classify by what the model does, not by keywords. A BERT-style model used for classification or embeddings is NLP, not LLM, unless text generation is described.",
        ],
        "avoid": ["model names", "framework names", "hardware"],
        "format": "Array of workload categories.",
        "example": "CV, VLM",
    },
    {
        "key": "intel_software_stack", "label": "Intel Software Stack", "owner": "llm",
        "aliases": ["Intel Software", "Intel Runtime", "Inference Engine", "Intel Tools"],
        "definition": "Intel software products explicitly named for the optimisation or deployment path.",
        "rules": [
            "List only Intel software products that the document itself names (for example OpenVINO, OpenVINO GenAI, Intel DL Streamer, LLM-Scaler).",
            "If the document names none, leave the value empty.",
        ],
        "avoid": ["PyTorch, ONNX, TensorRT, CUDA, DeepStream, vLLM, Docker (not Intel)", "hardware names"],
        "format": "Array of Intel software product names.",
        "example": "OpenVINO, OpenVINO GenAI",
    },
    {
        "key": "models", "label": "Models", "owner": "llm",
        "aliases": ["Model/s", "Model Name", "AI Models", "Model Architecture", "Topology"],
        "definition": "Named AI/ML models and architectures used or planned.",
        "rules": [
            "List every named model, not only the main one; keep exact names, versions and sizes.",
            "Include named adapters (e.g. LoRA) and graph model types (GNN, TGN) that are part of the design.",
            "Mark roles when stated (CV, VLM, main, candidate).",
        ],
        "avoid": ["frameworks", "serving engines", "hardware", "tasks without a model name"],
        "format": "Array of model names or roles; preserve exact names and versions.",
        "example": "CV: ModelA-v3\nVLM: ModelB-8B (main)",
    },
    {
        "key": "model_optimizations", "label": "Model Optimizations", "owner": "llm",
        "aliases": ["Precision Formats", "Quantization", "Model Precision", "Model Compression"],
        "definition": "Precision formats explicitly mentioned for the optimised models.",
        "rules": [
            "Extract only precision formats written in the document (INT4, INT8, FP16, FP32, BF16...).",
            "If none are written, leave the value empty.",
        ],
        "avoid": ["software engines", "hardware names", "LoRA/adapters", "other optimisation methods"],
        "format": "Array of precision formats.",
        "example": "INT8, FP16",
    },
    {
        "key": "os", "label": "OS", "owner": "llm",
        "aliases": ["Operating System", "Deployment OS", "Platform OS"],
        "definition": "Operating system and version of the workload environment.",
        "rules": [
            "Keep the exact name and version.",
            "Use separate lines only if training and inference differ.",
        ],
        "avoid": ["Docker", "Python/C++", "frameworks"],
        "format": "One line in most cases.",
        "example": "Ubuntu 24.04 LTS",
    },
    {
        "key": "intel_target_hardware", "label": "Intel Target Hardware", "owner": "llm",
        "aliases": ["Target Hardware", "Intel Platform", "Hardware Platform", "Intel System"],
        "definition": "Intel hardware that is targeted, preferred, proposed or evaluated for the optimisation.",
        "rules": [
            "Intel hardware only. The ISV's current NVIDIA/AMD hardware is NOT the Intel target; leave it out.",
            "Keep family, codename, SKU and accelerator count exactly as written; never guess a SKU.",
            "Add the status when stated: '- proposed', '- preferred', '- under evaluation'.",
        ],
        "avoid": ["NVIDIA/AMD", "cloud instance types with no Intel identification", "software"],
        "format": "Array of Intel platforms; preserve status in each item.",
        "example": "Intel Xeon 6 (Granite Rapids) - proposed",
    },
    {
        "key": "performance_metrics", "label": "Performance Metrics", "owner": "llm",
        "aliases": ["KPIs", "Evaluation Metrics", "Benchmark Metrics", "Metrics"],
        "definition": "Names of the measures used to judge performance (not their target values).",
        "rules": [
            "Give metric names and useful sub-types: throughput, FPS, end-to-end latency, p95/p99 latency, accuracy, recall, concurrency, memory, power, cost.",
            "No numbers or thresholds here; they belong in Success Criteria.",
        ],
        "avoid": ["numeric targets", "acceptance conditions"],
        "format": "Array of metric names; group sub-metrics in parentheses.",
        "example": "- Inference latency (detection, end-to-end)\n- Accuracy",
    },
    {
        "key": "success_criteria", "label": "Success Criteria", "owner": "llm",
        "aliases": ["Acceptance Criteria", "Targets", "Success Metrics", "Optimization Goals", "Benchmark Targets"],
        "definition": "Measurable targets and the conditions under which they apply.",
        "rules": [
            "Keep numbers, units, operators (<, <=, >=), percentiles, workload, concurrency, baseline and hardware exactly.",
            "Keep status words (target, proposed, evaluate). Do not turn an aspiration into a commitment or invent a number.",
            "Include a non-numeric condition only when stated as acceptance (e.g. 'maintain baseline accuracy').",
        ],
        "avoid": ["metric names without a target", "business claims"],
        "format": "Array of targets or acceptance conditions.",
        "example": "- Target <= 50 ms per frame for detection\n- Maintain baseline accuracy",
    },
    {
        "key": "dependencies", "label": "Dependencies", "owner": "llm",
        "aliases": ["Optimization Lead", "Prerequisites", "Collaboration Model", "Optimization Ownership"],
        "definition": "Who leads the optimisation, plus explicitly required availability items.",
        "rules": [
            "Allowed items ONLY: 'TSE-led optimization', 'Self-optimization (customer-led)', 'Co-development'.",
            "Add 'Availability of client benchmark scripts' ONLY if scripts are explicitly required.",
            "Add 'Hardware availability' ONLY if hardware availability is explicitly stated as a dependency.",
            "Add 'VM availability' ONLY if a VM is explicitly stated as a dependency.",
            "A target-hardware mention alone is not a dependency.",
        ],
        "avoid": ["datasets", "weights", "repositories", "licences", "people or meetings", "generic 'access to Intel resources'"],
        "format": "Array of approved dependency items.",
        "example": "- Co-development\n- Hardware availability",
    },
]

BY_KEY = {f["key"]: f for f in FIELD_INFORMATION}
FIELD_ORDER = [f["key"] for f in FIELD_INFORMATION]
LLM_FIELDS = [f["key"] for f in FIELD_INFORMATION if f["owner"] == "llm"]
ARRAY_FIELDS = {"intel_contact", "isv_contact", "use_case", "ai_workload", "intel_software_stack",
                "models", "model_optimizations", "intel_target_hardware", "performance_metrics",
                "success_criteria", "dependencies"}
assert len(FIELD_ORDER) == 17 and len(set(FIELD_ORDER)) == 17

# Optional: split the 16 LLM fields into 3 smaller calls per source (better for 3B models).
FIELD_GROUPS = [
    ["company_name", "product_name", "bu", "intel_contact", "isv_contact", "value_proposition"],
    ["use_case", "ai_workload", "models", "intel_software_stack", "model_optimizations", "os", "intel_target_hardware"],
    ["performance_metrics", "success_criteria", "dependencies"],
]
assert sorted(sum(FIELD_GROUPS, [])) == sorted(LLM_FIELDS)
