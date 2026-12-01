# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.
#
# This source code is licensed under the terms described in the LICENSE file in
# the root directory of this source tree.

"""
Demo backend for the branded UI.

Set RAG_DEMO_MODE=1 to run the full UI without a Llama Stack server, GPU,
or models. DemoClient mimics the small subset of the LlamaStackClient API
that the UI exercises (models, vector stores, toolgroups, chat completions,
Responses API, files, providers) with canned FantaCo knowledge so the whole
flow — chat, Direct RAG, Agent-based mode, uploads, inspect — can be demoed
anywhere (laptop, CI, sales call).
"""

import itertools
import logging
import re
import time
from types import SimpleNamespace

logger = logging.getLogger(__name__)


class _Obj(SimpleNamespace):
    """Attribute object that also supports dict-style access and to_dict()."""

    def to_dict(self):
        out = {}
        for key, value in self.__dict__.items():
            out[key] = value.to_dict() if isinstance(value, _Obj) else value
        return out

    def __getitem__(self, key):
        return self.__dict__[key]


# ---------------------------------------------------------------------------
# Canned FantaCo knowledge base (chunk text + source document)
# ---------------------------------------------------------------------------

_VECTOR_STORES = [
    {
        "id": "vs-hr-benefits",
        "name": "FantaCo HR & Benefits",
        "chunks": [
            {
                "text": "FantaCo Vacation & Time Off Policy: Full-time employees receive "
                        "22 days of paid vacation (PTO) per year, accrued at 1.83 days per "
                        "month, plus 10 public holidays. Up to 5 unused days may be carried "
                        "over into Q1 of the following year. Vacation requests are submitted "
                        "in Workday at least 2 weeks in advance and need manager approval.",
                "source": "FantaCo-Fabulous-HR-Benefits.pdf",
            },
            {
                "text": "FantaCo Parental Leave: Birth mothers receive 16 weeks of paid "
                        "leave; non-birth parents and adoptive parents receive 8 weeks of "
                        "paid leave, usable any time within 12 months of birth or placement. "
                        "Parental leave runs on top of any statutory entitlements.",
                "source": "FantaCo-Fabulous-HR-Benefits.pdf",
            },
            {
                "text": "FantaCo Benefits Enrollment: New hires have 30 days from their "
                        "start date to enroll in medical, dental and vision plans in the "
                        "BenefitsPortal. FantaCo covers 80% of the premium for employees "
                        "and 60% for dependents. Enrollment changes outside of Open "
                        "Enrollment require a qualifying life event.",
                "source": "FantaCo-Fabulous-HR-Benefits.pdf",
            },
            {
                "text": "FantaCo Onboarding Checklist (Week 1): collect your badge at "
                        "reception on day one, complete security awareness training, meet "
                        "your assigned onboarding buddy, and agree a 30-60-90 day plan with "
                        "your manager before the end of your first week.",
                "source": "FantaCo-Employee-Onboarding-Guide.pdf",
            },
        ],
    },
    {
        "id": "vs-it-support",
        "name": "FantaCo IT & Tech Support",
        "chunks": [
            {
                "text": "FantaCo IT Handbook - VPN Access: Install the GlobalSecure client "
                        "from the Company Portal, sign in with your FantaCo account and "
                        "approve the MFA push. VPN is required for internal HR and finance "
                        "systems when working remotely. Report connection issues to the "
                        "Service Desk (ext. 4357).",
                "source": "FantaCo-IT-Handbook.pdf",
            },
            {
                "text": "FantaCo IT Handbook - Password Policy: Passwords must be at least "
                        "14 characters, include letters, digits and a symbol, be rotated "
                        "every 90 days, and must not reuse your last 5 passwords. Passwords "
                        "are managed in the Identity Portal; MFA is mandatory on all "
                        "company accounts.",
                "source": "FantaCo-IT-Handbook.pdf",
            },
            {
                "text": "FantaCo IT Handbook - Software Requests: Standard software "
                        "(browsers, office suite, video conferencing) is preinstalled on "
                        "the TechGear Pro laptop. Non-standard software requires a ticket "
                        "in ServiceHub with a business justification; requests are reviewed "
                        "within 3 business days by IT Security.",
                "source": "FantaCo-IT-Handbook.pdf",
            },
            {
                "text": "FantaCo CloudSync Troubleshooting: CloudSync fails to sync large "
                        "Camtasia files over 2 GB. Workaround: enable chunked sync in "
                        "CloudSync settings (Advanced > Sync > Chunk large files), or split "
                        "the recording before uploading. Files over 10 GB must be shared "
                        "via FileShare links instead.",
                "source": "FantaCo-CloudSync-Failing-to-Sync-Large-Camtasia-Files.pdf",
            },
        ],
    },
    {
        "id": "vs-sales-procurement",
        "name": "FantaCo Sales & Procurement",
        "chunks": [
            {
                "text": "FantaCo Sales FAQ - Discount Approval: Account executives may "
                        "approve discounts up to 10%. Discounts between 10% and 20% require "
                        "regional director sign-off in CRM, and discounts above 20% require "
                        "VP of Sales plus Finance approval before a quote is sent.",
                "source": "FantaCo-Sales-FAQ.pdf",
            },
            {
                "text": "FantaCo Sales FAQ - Pricing Tiers: List pricing has three tiers: "
                        "Starter ($49/user/month), Business ($89/user/month) and Enterprise "
                        "(custom, minimum 100 users, annual contract). Volume discounts "
                        "start at 25 seats and are applied automatically in quotes.",
                "source": "FantaCo-Sales-FAQ.pdf",
            },
            {
                "text": "FantaCo Procurement Manual - Purchase Orders: All purchases start "
                        "with a request in ProcureNow. POs under $5,000 are approved by the "
                        "requester's manager, $5,000-$25,000 by the department head, and "
                        "above $25,000 by the CFO. Preferred vendors are listed in the "
                        "vendor catalog; new vendors require onboarding and a W-9.",
                "source": "FantaCo-Procurement.pdf",
            },
        ],
    },
]

# Demo answer templates keyed by topic keywords (query -> topic)
_TOPIC_KEYWORDS = {
    "vacation": ["vacation", "pto", "day off", "leave", "holiday", "time off"],
    "parental": ["parental", "maternity", "paternity", "baby", "adoptive"],
    "benefits": ["benefit", "insurance", "medical", "dental", "enroll", "premium"],
    "onboarding": ["onboarding", "first week", "buddy", "new hire", "new joiner", "30-60-90"],
    "vpn": ["vpn", "remote access", "globalsecure"],
    "password": ["password", "mfa", "credential", "rotate"],
    "software": ["software", "install", "license", "ticket"],
    "cloudsync": ["cloudsync", "sync", "camtasia", "large file"],
    "discount": ["discount", "approval", "sign-off"],
    "pricing": ["pricing", "price", "tier", "quote", "cost"],
    "procurement": ["purchase", "po ", "procure", "vendor", "order"],
}

_TOPIC_ANSWERS = {
    "vacation": (
        "Based on the **FantaCo HR & Benefits** documents: full-time employees receive "
        "**22 days of paid vacation (PTO) per year**, accrued at 1.83 days per month, plus "
        "10 public holidays. Up to **5 unused days** can be carried over into Q1 of the "
        "next year. Submit requests in **Workday at least 2 weeks in advance** and wait "
        "for manager approval before booking travel.\n\n"
        "📄 Source: `FantaCo-Fabulous-HR-Benefits.pdf` (Vacation & Time Off Policy)"
    ),
    "parental": (
        "The **FantaCo HR & Benefits** documents state: birth mothers receive **16 weeks "
        "of paid parental leave**; non-birth and adoptive parents receive **8 weeks of "
        "paid leave**, usable any time within 12 months of birth or placement. This runs "
        "on top of statutory entitlements.\n\n"
        "📄 Source: `FantaCo-Fabulous-HR-Benefits.pdf` (Parental Leave)"
    ),
    "benefits": (
        "From the **FantaCo HR & Benefits** documents: new hires have **30 days from "
        "their start date** to enroll in medical, dental and vision plans in the "
        "**BenefitsPortal**. FantaCo covers **80% of the employee premium** and 60% for "
        "dependents. Changes outside Open Enrollment need a qualifying life event.\n\n"
        "📄 Source: `FantaCo-Fabulous-HR-Benefits.pdf` (Benefits Enrollment)"
    ),
    "onboarding": (
        "The **Employee Onboarding Guide** lays out your first week: collect your badge "
        "at reception on day one, complete security awareness training, meet your "
        "assigned **onboarding buddy**, and agree a **30-60-90 day plan** with your "
        "manager before the end of week one.\n\n"
        "📄 Source: `FantaCo-Employee-Onboarding-Guide.pdf` (Week 1 Checklist)"
    ),
    "vpn": (
        "Per the **FantaCo IT Handbook**: install the **GlobalSecure** client from the "
        "Company Portal, sign in with your FantaCo account and approve the **MFA push**. "
        "VPN is required for internal HR and finance systems when working remotely. "
        "Connection issues go to the Service Desk (**ext. 4357**).\n\n"
        "📄 Source: `FantaCo-IT-Handbook.pdf` (VPN Access)"
    ),
    "password": (
        "The **FantaCo IT Handbook** password policy: at least **14 characters** with "
        "letters, digits and a symbol, rotated **every 90 days**, and no reuse of your "
        "last **5 passwords**. Passwords are managed in the Identity Portal and **MFA is "
        "mandatory** on all company accounts.\n\n"
        "📄 Source: `FantaCo-IT-Handbook.pdf` (Password Policy)"
    ),
    "software": (
        "Per the **FantaCo IT Handbook**: standard software (browsers, office suite, "
        "video conferencing) is preinstalled on the **TechGear Pro** laptop. For "
        "non-standard software, open a ticket in **ServiceHub** with a business "
        "justification — IT Security reviews within **3 business days**.\n\n"
        "📄 Source: `FantaCo-IT-Handbook.pdf` (Software Requests)"
    ),
    "cloudsync": (
        "The CloudSync troubleshooting guide documents this exact issue: sync fails for "
        "large Camtasia files **over 2 GB**. Enable **chunked sync** (CloudSync settings "
        "→ Advanced → Sync → *Chunk large files*) or split the recording before "
        "uploading. Files over **10 GB** must be shared via **FileShare** links.\n\n"
        "📄 Source: `FantaCo-CloudSync-Failing-to-Sync-Large-Camtasia-Files.pdf`"
    ),
    "discount": (
        "From the **FantaCo Sales FAQ**: account executives can approve discounts up to "
        "**10%**; **10–20%** requires regional director sign-off in CRM; **above 20%** "
        "requires VP of Sales **plus Finance** approval before a quote is sent.\n\n"
        "📄 Source: `FantaCo-Sales-FAQ.pdf` (Discount Approval)"
    ),
    "pricing": (
        "The **FantaCo Sales FAQ** lists three pricing tiers: **Starter** "
        "($49/user/month), **Business** ($89/user/month) and **Enterprise** (custom, "
        "minimum 100 users, annual contract). Volume discounts start automatically at "
        "**25 seats**.\n\n"
        "📄 Source: `FantaCo-Sales-FAQ.pdf` (Pricing Tiers)"
    ),
    "procurement": (
        "Per the **FantaCo Procurement Manual**: every purchase starts as a request in "
        "**ProcureNow**. POs under **$5,000** need manager approval, **$5,000–$25,000** "
        "the department head, and **above $25,000** the CFO. Use preferred vendors from "
        "the vendor catalog; new vendors need onboarding and a W-9.\n\n"
        "📄 Source: `FantaCo-Procurement.pdf` (Purchase Orders)"
    ),
}

_GENERIC_ANSWER = (
    "This is **demo mode** (RAG_DEMO_MODE=1), so responses are simulated by the UI "
    "instead of a real Llama Stack server. Try one of these questions to see a "
    "grounded answer:\n\n"
    "- *How many vacation days do I get?* (HR & Benefits)\n"
    "- *How do I set up the VPN?* (IT & Tech Support)\n"
    "- *What discount can I approve?* (Sales & Procurement)\n\n"
    "Deploy the full stack (see the Deployment options section in the README) to "
    "connect a real LLM and your own documents."
)

_DEMO_MODEL_ID = "demo-llama-3.2-3b-instruct"


def _match_topic(query):
    """Match a query to a canned topic by keyword overlap."""
    q = f" {query.lower()} "
    scores = {}
    for topic, keywords in _TOPIC_KEYWORDS.items():
        scores[topic] = sum(1 for kw in keywords if kw in q)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def _demo_answer(query, has_context=True):
    """Build the canned assistant answer for a query."""
    topic = _match_topic(query)
    if topic is None or topic not in _TOPIC_ANSWERS:
        return _GENERIC_ANSWER
    return _TOPIC_ANSWERS[topic]


def _chunk_objs(store, query, max_num_results):
    """Rank a store's chunks against the query and return result objects."""
    q_words = set(re.findall(r"\w+", query.lower()))

    def score(chunk):
        c_words = set(re.findall(r"\w+", chunk["text"].lower()))
        return len(q_words & c_words)

    ranked = sorted(store["chunks"], key=score, reverse=True)
    results = []
    for chunk in ranked[: max(1, max_num_results)]:
        results.append(
            _Obj(
                content=[_Obj(type="text", text=chunk["text"])],
                attributes={"source": chunk["source"]},
                score=round(0.55 + 0.01 * score(chunk), 4),
            )
        )
    return results


class _DemoModels:
    def list(self):
        return [
            _Obj(
                identifier=_DEMO_MODEL_ID,
                id=_DEMO_MODEL_ID,
                model_type="llm",
                provider_id="demo-vllm",
                to_dict=lambda: {"identifier": _DEMO_MODEL_ID, "model_type": "llm"},
            ),
            _Obj(
                identifier="all-MiniLM-L6-v2",
                id="all-MiniLM-L6-v2",
                model_type="embedding",
                provider_id="demo-vllm",
                to_dict=lambda: {
                    "identifier": "all-MiniLM-L6-v2",
                    "model_type": "embedding",
                },
            ),
        ]


class _DemoShields:
    def list(self):
        return []


class _DemoToolgroups:
    def list(self):
        return [_Obj(identifier="builtin::rag", to_dict=lambda: {"identifier": "builtin::rag"})]


class _DemoTools:
    def list(self, toolgroup_id=None, **kwargs):
        if toolgroup_id == "builtin::rag":
            return [_Obj(name="builtin::rag/knowledge_search")]
        return []


class _DemoProviders:
    def list(self):
        return [
            _Obj(
                api="inference",
                provider_id="demo-vllm",
                provider_type="remote::vllm",
                config={},
                to_dict=lambda: {"api": "inference", "provider_id": "demo-vllm"},
            ),
            _Obj(
                api="vector_io",
                provider_id="demo-pgvector",
                provider_type="remote::pgvector",
                config={},
                to_dict=lambda: {"api": "vector_io", "provider_id": "demo-pgvector"},
            ),
        ]


class _DemoConversations:
    def create(self, **kwargs):
        return _Obj(id="demo-conversation-001", to_dict=lambda: {"id": "demo-conversation-001"})


class _DemoVectorStoreFiles:
    """Files attached to demo vector stores, tracked in memory."""

    def __init__(self, parent):
        self._parent = parent

    def create(self, vector_store_id=None, file_id=None, attributes=None, **kwargs):
        store = self._parent._files_by_store.setdefault(vector_store_id, [])
        store.append(
            _Obj(
                id=file_id,
                attributes=attributes or {},
                status="completed",
                to_dict=lambda: {"id": file_id, "attributes": attributes or {}},
            )
        )
        return store[-1]

    def list(self, vector_store_id=None, **kwargs):
        files = self._parent._files_by_store.get(vector_store_id, [])
        return _Obj(data=list(files))

    def delete(self, file_id=None, vector_store_id=None, **kwargs):
        files = self._parent._files_by_store.get(vector_store_id, [])
        self._parent._files_by_store[vector_store_id] = [
            f for f in files if f.id != file_id
        ]


class _DemoVectorStores:
    def __init__(self):
        self._stores = [
            _Obj(
                id=s["id"],
                name=s["name"],
                to_dict=lambda s=s: {"id": s["id"], "name": s["name"]},
            )
            for s in _VECTOR_STORES
        ]
        self._chunks_by_store = {s["id"]: s["chunks"] for s in _VECTOR_STORES}
        self._files_by_store = {}
        self._ids = itertools.count(100)
        self.files = _DemoVectorStoreFiles(self)

    def list(self):
        return list(self._stores)

    def create(self, name=None, **kwargs):
        vdb_id = f"vs-demo-{next(self._ids)}"
        store = _Obj(id=vdb_id, name=name or vdb_id, to_dict=lambda: {"id": vdb_id, "name": name})
        self._stores.append(store)
        self._chunks_by_store[vdb_id] = []
        return store

    def search(self, vector_store_id=None, query=None, max_num_results=5, **kwargs):
        chunks = self._chunks_by_store.get(vector_store_id, [])
        if chunks and query:
            data = _chunk_objs(
                {"chunks": chunks, "id": vector_store_id}, query, max_num_results
            )
        else:
            data = []
        return _Obj(data=data, search_query=query)


class _DemoFiles:
    def __init__(self):
        self._files = {}
        self._ids = itertools.count(500)

    def create(self, file=None, purpose=None, **kwargs):
        file_id = f"file-demo-{next(self._ids)}"
        filename = getattr(file, "name", None) or "uploaded-file"
        self._files[file_id] = filename
        return _Obj(id=file_id, filename=filename, purpose=purpose)

    def retrieve(self, file_id, **kwargs):
        return _Obj(id=file_id, filename=self._files.get(file_id, "unknown"))


class _DemoCompletions:
    """Chat Completions API with streamed canned answers."""

    @staticmethod
    def _chunks_for(text):
        for word in text.split(" "):
            yield _Obj(
                choices=[_Obj(delta=_Obj(content=word + " "), finish_reason=None)],
                model=_DEMO_MODEL_ID,
            )

    def create(self, model=None, messages=None, stream=False, **kwargs):
        query = ""
        system_prompt = ""
        for msg in reversed(messages or []):
            if msg.get("role") == "user":
                query = msg.get("content", "")
                break
        for msg in messages or []:
            if msg.get("role") == "system":
                system_prompt = msg.get("content", "")
                break

        # When the prompt carries RAG context, answer from the context section
        context_match = re.search(
            r"CONTEXT:\s*(.+?)\s*QUERY:", query, re.DOTALL
        )
        if context_match:
            answer = _demo_answer(query.split("QUERY:")[-1])
        else:
            answer = _demo_answer(query)

        if stream:
            return self._chunks_for(answer)
        return _Obj(
            choices=[_Obj(delta=None, message=_Obj(content=answer))],
            model=model or _DEMO_MODEL_ID,
        )


class _DemoResponses:
    """Responses API (agent mode) emitting the event types agent.py consumes."""

    def create(self, **kwargs):
        input_items = kwargs.get("input") or kwargs.get("messages") or []
        query = ""
        for item in reversed(list(input_items)):
            content = item.get("content") if isinstance(item, dict) else None
            if content:
                query = content if isinstance(content, str) else str(content)
                break

        answer = _demo_answer(query)

        yield _Obj(type="response.created", response=None)
        for word in answer.split(" "):
            yield _Obj(type="response.output_text.delta", delta=word + " ")
        yield _Obj(
            type="response.completed",
            response=_Obj(output_text=answer, status="completed"),
        )


class DemoClient:
    """Drop-in stand-in for LlamaStackClient covering the UI's API surface."""

    def __init__(self):
        self.models = _DemoModels()
        self.shields = _DemoShields()
        self.toolgroups = _DemoToolgroups()
        self.tools = _DemoTools()
        self.providers = _DemoProviders()
        self.conversations = _DemoConversations()
        self.vector_stores = _DemoVectorStores()
        self.files = _DemoFiles()
        self.chat = SimpleNamespace(completions=_DemoCompletions())
        self.responses = _DemoResponses()

        # Lightweight no-op / empty surfaces for pages outside the main nav
        self.safety = SimpleNamespace(
            run_shield=lambda **kwargs: _Obj(violation=None)
        )
        self.scoring_functions = SimpleNamespace(list=lambda: [])
        self.benchmarks = SimpleNamespace(list=lambda: [])
        self.datasets = SimpleNamespace(
            list=lambda: [], iterrows=lambda **kwargs: iter([])
        )
        self.scoring = SimpleNamespace(score=lambda **kwargs: _Obj(results={}))
        self.eval = SimpleNamespace(
            evaluate_rows=lambda **kwargs: _Obj(aggregate_metrics={}, generations=[])
        )
