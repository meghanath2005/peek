/* Research measurements and scoring dialogs. */
window.MetaEditor = (() => {
  const groups = {
    "Demographics and history": ["RIDAGEYR", "RIAGENDR", "RIDRETH3", "Diabetes_Status"],
    "Body measurements": ["BMXBMI", "BMXWAIST"],
    "Metabolic panel": ["LBXGLU", "LBXGH", "LBXTR", "LBDHDD", "LBXSCH"],
    "Liver and blood panel": ["LBXSATSI", "LBXSASSI", "LBXSGTSI", "LBXSUA", "LBXSTB", "LBXSAL", "LBXPLTSI"]
  };
  const categoryNames = {
    RIAGENDR: {1:"Male", 2:"Female"},
    RIDRETH3: {1:"Mexican American", 2:"Other Hispanic", 3:"Non-Hispanic White", 4:"Non-Hispanic Black", 6:"Non-Hispanic Asian", 7:"Other / multiracial"},
    Diabetes_Status: {0:"No reported diagnosis", 1:"Reported diagnosis"}
  };
  const activeBenchmarks = new WeakMap();
  let featureData;
  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== undefined) el.textContent = text;
    return el;
  }
  function button(label, cls) {
    const el = node("button", cls, label);
    el.type = "button";
    return el;
  }
  async function api(path, body) {
    const options = body === undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)};
    const response = await fetch(path, options);
    const data = await response.json();
    if (!response.ok) {
      const message = Array.isArray(data.detail) ? data.detail.map(x => x.msg).join(". ") : data.detail;
      throw Error(message || "The request could not be completed.");
    }
    return data;
  }
  async function features() {
    if (!featureData) featureData = await api("/api/features");
    return featureData.features;
  }
  function createDialog(title, subtitle) {
    const dialog = document.querySelector("#editor");
    const shell = node("section","me-shell");
    const head = node("div","me-head");
    const heading = node("h2","me-title",title);
    heading.id = "me-title";
    dialog.setAttribute("aria-labelledby",heading.id);
    const close = button("×","me-close");
    close.setAttribute("aria-label","Close dialog");
    close.onclick = () => dialog.close();
    head.append(heading, close);
    const body = node("div","me-body");
    const status = node("p","me-status","Loading measurements…");
    status.setAttribute("role","status");
    const foot = node("footer","me-footer");
    shell.append(head, node("p","me-sub",subtitle), body, status, foot);
    dialog.replaceChildren(shell);
    if (!dialog.open) dialog.showModal();
    return {dialog, body, status, foot, current: () => dialog.open && shell.isConnected};
  }
  function makeField(feature, value) {
    const field = node("label","me-field");
    const title = node("span","me-field-title",feature.label);
    if (feature.unit) title.append(node("small","me-unit",feature.unit));
    const input = feature.choices ? node("select") : node("input");
    if (feature.choices) {
      input.add(new Option("Select an option", ""));
      for (const n of feature.choices) input.add(new Option(categoryNames[feature.key]?.[n] || n, String(n)));
    } else {
      input.type = "number";
      input.step = "any";
      input.min = feature.min;
      input.max = feature.max;
      input.title = "Model range " + feature.min + " to " + feature.max;
    }
    input.name = feature.key;
    input.required = true;
    input.value = value;
    field.append(title,input);
    return field;
  }
  function downloadTemplate(schema) {
    const link = node("a");
    const url = URL.createObjectURL(new Blob([schema.map(field => field.key).join(",")+"\r\n"],{type:"text/csv"}));
    link.href = url;
    link.download = "metalens-measurements.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }
  async function newAssessment(element, onPrediction, onDirty) {
    const shell = node("div","me-shell me-inline");
    const status = node("p","me-status","Loading measurement fields…");
    status.setAttribute("role","status");
    shell.append(status);
    element.replaceChildren(shell);
    try {
      const schema = await features();
      if (!element.contains(shell)) return;
      const form = node("form","me-form");
      const inputFile = node("input","me-file");
      inputFile.type = "file";
      inputFile.accept = ".csv,text/csv";
      const upload = button("Import CSV","me-secondary");
      const template = button("Download template","me-link");
      upload.onclick = () => inputFile.click();
      template.onclick = () => downloadTemplate(schema);
      const tools = node("div","me-tools");
      tools.append(upload,template,inputFile);
      for (const [name,keys] of Object.entries(groups)) {
        const section = node("fieldset","me-group");
        section.append(node("legend","",name));
        const grid = node("div","me-grid");
        for (const key of keys) {
          const spec = schema.find(field => field.key === key);
          grid.append(makeField(spec,""));
        }
        section.append(grid);
        form.append(section);
      }
      const footer = node("div","me-footer");
      const reset = button("Clear form","me-secondary");
      const submit = button("Calculate assessment","me-primary");
      submit.type = "submit";
      footer.append(reset,submit);
      form.append(footer);
      shell.replaceChildren(tools,form,status);
      status.textContent = "";
      let revision = 0;
      function invalidate() {
        revision++;
        onDirty();
        status.textContent = "";
        submit.disabled = false;
      }
      reset.onclick = () => {
        form.reset();
        inputFile.value = "";
        invalidate();
        form.querySelector("input, select").focus();
      };
      form.oninput = invalidate;
      inputFile.onchange = async () => {
        const selected = inputFile.files[0];
        if (!selected) return;
        invalidate();
        const version = revision;
        submit.disabled = true;
        status.textContent = "Validating CSV measurements…";
        try {
          if (selected.size > 32768) throw Error("Use a single-row CSV under 32 KB.");
          const {values} = await api("/api/import",{csv:await selected.text()});
          if (version !== revision || !element.contains(shell)) return;
          for (const [key,value] of Object.entries(values)) form.elements.namedItem(key).value = value;
          status.textContent = "Measurements imported. Review the values and calculate the assessment.";
        } catch (error) {
          if (version === revision) status.textContent = error.message;
        } finally {
          inputFile.value = "";
          if (version === revision) submit.disabled = false;
        }
      };
      form.onsubmit = async event => {
        event.preventDefault();
        if (submit.disabled) return;
        invalidate();
        const version = revision;
        const raw = Object.fromEntries([...new FormData(form)].map(([key,value]) => [key,Number(value)]));
        submit.disabled = true;
        status.textContent = "Calculating the probability and SHAP contributions…";
        try {
          const result = await api("/api/predict",raw);
          if (version !== revision || !element.contains(shell)) return;
          onPrediction({...result,id:"New assessment",raw,scenario:null});
          status.textContent = "Assessment calculated.";
        } catch (error) {
          if (version === revision) status.textContent = error.message;
        } finally {
          if (version === revision) submit.disabled = false;
        }
      };
    } catch (error) { status.textContent = error.message; }
  }
  function stat(label,value) {
    const el = node("div","me-stat");
    el.append(node("span","",label),node("strong","",value));
    return el;
  }
  async function renderBenchmarks(card, element) {
    const token = {};
    activeBenchmarks.set(element,token);
    element.textContent = "Loading scores…";
    try {
      const data = await api("/api/benchmarks",card.raw);
      if (activeBenchmarks.get(element) !== token) return;
      const scores = node("div","me-stats");
      scores.append(stat("Fatty Liver Index",data.fli.toFixed(1)), stat("Hepatic Steatosis Index",data.hsi.toFixed(1)));
      element.replaceChildren(scores,node("p","me-note","FLI and HSI are index scores. The model probability uses a separate scale."));
    } catch (error) { if (activeBenchmarks.get(element) === token) element.textContent = error.message; }
  }
  async function openScenario(card) {
    const view = createDialog("What-if simulation","Change BMI and waist circumference to explore how the research model responds.");
    try {
      const schema = await features();
      if (!view.current()) return;
      const form = node("form","me-grid");
      for (const key of ["BMXBMI","BMXWAIST"]) form.append(makeField(schema.find(f => f.key === key),card.raw[key]));
      const results = node("div","me-results");
      results.setAttribute("aria-live","polite");
      view.body.append(form,results);
      const simulate = button("Run simulation","me-primary");
      const generate = button("Find threshold crossing","me-secondary");
      view.foot.append(generate,simulate);
      simulate.onclick = () => form.requestSubmit();
      let revision = 0;
      form.oninput = () => { revision++; results.replaceChildren(); view.status.textContent = ""; };
      generate.onclick = async () => {
        const version = revision;
        generate.disabled = simulate.disabled = true;
        view.status.textContent = "Searching model scenarios…";
        try {
          const found = await api("/api/generate",card.raw);
          if (!view.current() || version !== revision) return;
          if (!found.found) { view.status.textContent = found.message; return; }
          form.elements.BMXBMI.value = found.bmi;
          form.elements.BMXWAIST.value = found.waist;
          showResult(found,"Grid search");
        } catch (error) { if (version === revision) view.status.textContent = error.message; }
        finally { generate.disabled = simulate.disabled = false; }
      };
      form.onsubmit = async event => {
        event.preventDefault();
        if (simulate.disabled) return;
        const version = revision;
        simulate.disabled = generate.disabled = true;
        view.status.textContent = "Scoring the scenario…";
        try {
          const d = await api("/api/simulate",{values:card.raw,bmi:Number(form.elements.BMXBMI.value),waist:Number(form.elements.BMXWAIST.value)});
          if (!view.current() || version !== revision) return;
          showResult(d,"Manual simulation");
        } catch (error) { if (version === revision) view.status.textContent = error.message; }
        finally { simulate.disabled = generate.disabled = false; }
      };
      function showResult(d,method) {
          const stats = node("div","me-stats");
          stats.append(stat("Original probability",(d.baseline*100).toFixed(1)+"%"),stat("Simulated probability",(d.probability*100).toFixed(1)+"%"));
          const checkList = node("ul","me-checks");
          for (const [key,pass] of Object.entries(d.checks)) {
            const row = node("li");
            row.append(node("span","",key.replaceAll("_"," ")),node("strong",pass?"me-pass":"me-neutral",pass?"Passed":"Outside rubric"));
            checkList.append(row);
          }
          const delta = (d.delta_pp>0?"+":"")+d.delta_pp.toFixed(1)+" percentage points";
          results.replaceChildren(stats,node("p","me-note",method+" · "+delta+" · "+(d.crossed?"Crosses":"Remains on the same side of")+" the 50% threshold."),node("h3","me-mini","Scenario checks"),checkList);
          view.status.textContent = "";
      }
      view.status.textContent = "All other raw measurements stay fixed. This simulation describes model behavior.";
    } catch (error) { view.status.textContent = error.message; }
  }
  return {newAssessment,renderBenchmarks,openScenario};
})();
