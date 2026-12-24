import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("completed feedback renders cited values and separates missing rubric requirements", async () => {
  const server = await createServer({ configFile: false, server: { middlewareMode: true }, appType: "custom" });
  try {
    const { ClinicalFeedback } = await server.ssrLoadModule("/workspace/clinical-workspace.tsx");
    const projection = { status: "encounter_complete", elapsed_ms: 1000, data: {
      clinical: {
        diagnosis_catalog: [{ id: "renal_dysfunction_unspecified", label: "Renal dysfunction" }],
        investigations: [{ id: "chemistry", label: "Chemistry panel" }],
        evidence: [{ id: "e1", kind: "investigation", label: "Chemistry panel", source_ms: 10, at_ms: 20,
          body: { measurements: [{ name: "Creatinine", value: 92, unit: "µmol/L", reference: "illustrative" }] } }],
      },
      submission: { leading_diagnosis: "renal_dysfunction_unspecified", reasoning: "<script>note</script>" },
      debrief: {
        reference_diagnoses: ["renal_dysfunction_unspecified"], reference_explanation: [],
        dimensions: {
          diagnostic_accuracy: { status: "appropriate_uncertainty" },
          evidence_binding: { status: "partial", cited_findings: ["Visible change"], missing_findings: ["Compatible history"] },
          test_selection: { status: "incomplete", missing_released: ["chemistry"] },
        },
        key_evidence: [{ item_id: "e1", observation: "Chemistry panel", cited: true, supports: [] }],
        uncertainty: {}, sources: [],
      },
    } };
    const html = renderToStaticMarkup(React.createElement(ClinicalFeedback, { projection, client: { canAct: () => true } }));
    for (const text of ["Appropriate uncertainty", "Requirements met by citations", "Compatible history",
      "Core investigations unreleased at submission", "Cited observations", "Creatinine", "92", "µmol/L",
      "Your submission", "&lt;script&gt;note&lt;/script&gt;"])
      assert.ok(html.includes(text), text);
  } finally { await server.close(); }
});
