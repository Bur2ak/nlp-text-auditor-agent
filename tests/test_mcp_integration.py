"""MCP protokolü entegrasyon testi: sunucu alt süreç olarak başlar, araçlar keşfedilir
ve gerçekten MCP üzerinden çağrılır (LLM gerektirmez)."""

import os

os.environ["NER_ENABLED"] = "0"

from agent.core import TextAuditorAgent
from agent.state import AgentState

EXPECTED_TOOLS = {
    "load_document", "analyze_readability_and_lexical", "detect_pii_entities",
    "mask_entities", "check_corpus_similarity", "get_document", "submit_revision",
}


async def test_discovery_and_calls():
    async with TextAuditorAgent() as agent:
        assert {t.name for t in agent.tools} == EXPECTED_TOOLS
        st = AgentState("test")

        rec = await agent.call_tool(st, "load_document", {"path": "examples/tr_pii_akademik.txt"})
        assert rec.ok and st.doc_id == "doc_1"

        rec = await agent.call_tool(st, "mask_entities", {"doc_id": "doc_1"})
        assert rec.ok and rec.result["version"] == 2

        rec = await agent.call_tool(st, "detect_pii_entities", {"doc_id": "doc_1"})
        assert rec.ok and not rec.result["pii_found"]

        # Hata yolu: protokol üzerinden isError döner, istisna fırlamaz
        rec = await agent.call_tool(st, "analyze_readability_and_lexical", {"doc_id": "doc_404"})
        assert not rec.ok and "Unknown doc_id" in rec.result
