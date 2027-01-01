import { mathjax } from "mathjax-full/js/mathjax.js";
import { TeX } from "mathjax-full/js/input/tex.js";
import { MathML } from "mathjax-full/js/output/mathml.js";
import { liteAdaptor } from "mathjax-full/js/adaptors/liteAdaptor.js";
import { RegisterHTMLHandler } from "mathjax-full/js/handlers/html.js";
import { mml2omml } from "mathml2omml";

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const tex = new TeX({ packages: ["base", "ams", "newcommand", "noundefined"] });
const mathml = new MathML({ fontCache: "none" });
const document = mathjax.document("", { InputJax: tex, OutputJax: mathml });

let input = "";
for await (const chunk of process.stdin) input += chunk;
const expressions = JSON.parse(input || "[]");
const output = expressions.map((expression) => {
  const node = document.convert(expression, { display: false });
  const markup = adaptor.outerHTML(node);
  return mml2omml(markup);
});
process.stdout.write(JSON.stringify(output));
