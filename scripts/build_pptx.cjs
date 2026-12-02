#!/usr/bin/env node
"use strict";

// Portable fallback for new decks with native text, embedded images, and speaker notes.
const fs = require("node:fs");
const path = require("node:path");
const {createRequire} = require("node:module");

const palette = {
  paper: "F7F8F4",
  ink: "183435",
  muted: "466264",
  accent: "00695D",
  light: "E1EFEB",
  line: "CEDDD7",
  white: "FFFFFF",
};
const wide = 13.333333;
const usage = "Usage: node build_pptx.cjs <spec.json> <output.pptx> [--module <pptxgenjs path>]";

function stringValue(value, label) {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error(label + " needs nonempty text.");
  }
  return value.trim();
}

function textArray(value, label) {
  if (!Array.isArray(value)) {
    throw new Error(label + " must be an array of text.");
  }
  return value.map((entry, index) => stringValue(entry, label + " item " + (index + 1)));
}

function loadSpecification(source) {
  const file = JSON.parse(fs.readFileSync(source, "utf8").replace(/^\uFEFF/, ""));
  if (!Array.isArray(file.slides) || !file.slides.length) {
    throw new Error("Specify at least one slide.");
  }
  return {
    title: file.title || file.slides[0].title,
    fontFace: file.fontFace || "Aptos",
    slides: file.slides.map((page, index) => {
      const label = "Slide " + (index + 1);
      const title = stringValue(page.title, label + " title");
      const notes = typeof page.notes === "string"
        ? [stringValue(page.notes, label + " notes")]
        : textArray(page.notes, label + " notes");
      if (!notes.length) throw new Error(label + " needs speaker notes.");
      const points = textArray(page.points ?? [], label + " points");
      let figure;
      if (page.figure) {
        const figureFile = path.resolve(path.dirname(source), stringValue(page.figure.path, label + " figure path"));
        if (!fs.statSync(figureFile).isFile()) throw new Error(label + " figure path is not a file.");
        figure = {
          file: figureFile,
          caption: page.figure.caption || "",
          alt: page.figure.alt || page.figure.caption || title,
          source: page.figure.source || "",
        };
      }
      return {title, subtitle: page.subtitle || "", points, figure, notes};
    }),
  };
}

function pptxLibrary(source, modulePath) {
  let entry;
  try {
    entry = modulePath ? require.resolve(path.resolve(modulePath))
      : require.resolve("pptxgenjs", {paths: [path.dirname(source), process.cwd(), __dirname]});
  } catch (error) {
    if (error.code !== "MODULE_NOT_FOUND") throw error;
    throw new Error("Locate an installed pptxgenjs package or pass its trusted path with --module.");
  }
  const imageModule = createRequire(entry)("image-size");
  return {PptxGenJS: require(entry), measureImage: imageModule.imageSize ?? imageModule.default ?? imageModule};
}

function addText(slide, value, frame, options = {}) {
  slide.addText(value, {
    ...frame, margin: 0, color: palette.ink, valign: "mid", fit: "shrink", ...options,
  });
}

function addPoints(slide, points, x, y, w, h, paired = false) {
  if (!points.length) return;
  const slot = Math.min(h / points.length, 1.08);
  if (slot < 0.39) throw new Error("Split the points across slides to keep them readable.");
  const start = paired ? y + (h - points.length * slot) / 2 : y;
  points.forEach((line, index) => {
    const top = start + index * slot;
    addText(slide, line, {x: x + 0.23, y: top, w: w - 0.23, h: slot - 0.07}, {
      fontSize: paired ? 19 : 21, bullet: {indent: 17}, hanging: 4, valign: "mid",
    });
  });
}

function addFooter(slide, pptx, number, total, dark) {
  const color = dark ? palette.light : palette.muted;
  slide.addShape(pptx.ShapeType.line, {
    x: 0.7, y: 6.96, w: 11.93, h: 0, line: {color: dark ? "507274" : palette.line, width: 0.9},
  });
  addText(slide, String(number) + " / " + String(total), {x: 11.55, y: 7.03, w: 1.07, h: 0.22}, {
    align: "right", fontSize: 10, color,
  });
}

function addFigure(slide, pptx, measureImage, item, width, top) {
  const x = 0.7;
  slide.addShape(pptx.ShapeType.rect, {
    x, y: top, w: width, h: 4.45,
    fill: {color: palette.white}, line: {color: palette.line, width: 0.9},
  });
  const size = measureImage(fs.readFileSync(item.file));
  if (!size.width || !size.height) throw new Error("Cannot determine figure dimensions for " + item.file);
  const scale = Math.min((width - 0.18) / size.width, 4.27 / size.height);
  const imageWidth = size.width * scale;
  const imageHeight = size.height * scale;
  slide.addImage({
    path: item.file,
    x: x + (width - imageWidth) / 2,
    y: top + (4.45 - imageHeight) / 2,
    w: imageWidth, h: imageHeight,
    altText: item.alt,
  });
  if (item.caption || item.source) {
    const sourceLink = /^https?:\/\//.test(item.source) ? {url: item.source} : undefined;
    addText(slide, item.caption || item.source, {x, y: top + 4.53, w: width, h: 0.34}, {
      fontSize: 11, color: palette.muted, ...(sourceLink ? {hyperlink: sourceLink} : {}),
    });
  }
}

function addPage(pptx, measureImage, page, index, total) {
  const slide = pptx.addSlide();
  const cover = index === 0 && !page.figure && page.points.length === 0;
  slide.background = {color: cover ? palette.ink : palette.paper};
  if (cover) {
    addText(slide, page.title, {x: 0.7, y: 2.1, w: wide - 1.4, h: 1.22}, {
      fontSize: 39, bold: true, color: palette.white,
    });
    if (page.subtitle) {
      addText(slide, page.subtitle, {x: 0.71, y: 3.58, w: 11.9, h: 0.75}, {
        fontSize: 20, color: palette.light,
      });
    }
  } else {
    addText(slide, page.title, {x: 0.7, y: 0.44, w: 11.93, h: 0.63}, {fontSize: 29, bold: true});
    if (page.subtitle) {
      addText(slide, page.subtitle, {x: 0.71, y: 1.11, w: 11.9, h: 0.38}, {
        fontSize: 15, color: palette.muted,
      });
    }
    if (page.figure) {
      const paired = page.points.length > 0;
      addFigure(slide, pptx, measureImage, page.figure, paired ? 7.22 : 11.93, 1.65);
      if (paired) addPoints(slide, page.points, 8.17, 1.88, 4.46, 4.24, true);
    } else {
      addPoints(slide, page.points, 0.72, 1.9, 11.9, 4.4);
    }
  }
  addFooter(slide, pptx, index + 1, total, cover);
  const noteParagraphs = page.notes.slice();
  if (page.figure?.source && !noteParagraphs.some(line => line.includes(page.figure.source))) {
    noteParagraphs.push("配图来源 " + page.figure.source);
  }
  slide.addNotes(noteParagraphs.join("\n\n"));
}

async function main(args) {
  if (args.length !== 2 && !(args.length === 4 && args[2] === "--module")) throw new Error(usage);
  const source = path.resolve(args[0]);
  const output = path.resolve(args[1]);
  if (path.extname(output).toLowerCase() !== ".pptx") throw new Error("Output needs a .pptx extension.");
  if (fs.existsSync(output)) throw new Error("Output already exists. Export a draft to a new path.");
  const spec = loadSpecification(source);
  const {PptxGenJS, measureImage} = pptxLibrary(source, args[3]);
  const pptx = new PptxGenJS();
  pptx.layout = "LAYOUT_WIDE";
  pptx.title = spec.title;
  pptx.subject = spec.title;
  pptx.theme = {headFontFace: spec.fontFace, bodyFontFace: spec.fontFace, lang: "zh-CN"};
  spec.slides.forEach((page, index) => addPage(pptx, measureImage, page, index, spec.slides.length));
  await pptx.writeFile({fileName: output, compression: true});
  console.log("Wrote " + spec.slides.length + " slides with native speaker notes to " + output);
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
