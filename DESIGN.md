---
name: AskMirror
description: A bilingual offline journal of how people use AI.
colors:
  leaf: "#155846"
  rust: "#a54120"
  q: "#23644f"
  c: "#79a58b"
  t: "#d36b3f"
  status: "#6a88a2"
  o: "#b5b4aa"
  sun: "#c69532"
  paper: "#faf8f1"
  wash: "#f0ede2"
  hover: "#e9e6da"
  ink: "#212f2a"
  dim: "#676a5f"
  rule: "#d9d7c9"
  line: "#b8bcab"
typography:
  display:
    fontFamily: 'Folio, Han, "Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif'
    fontSize: "clamp(48px, 6.8vw, 86px)"
    fontWeight: 440
    lineHeight: 1
    letterSpacing: "-0.04em"
  headline:
    fontFamily: 'Folio, Han, "Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif'
    fontSize: "32px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.04em"
  title:
    fontFamily: 'Folio, Han, "Songti SC", "STSong", "Noto Serif CJK SC", Georgia, serif'
    fontSize: "22px"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "0.04em"
  body:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
    fontSize: "14px"
    lineHeight: 1.55
  label:
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif'
    fontSize: "13px"
    fontWeight: 500
rounded:
  badge: "4px"
  control: "6px"
  group: "8px"
spacing:
  compact: "3px"
  label: "9px"
  inset: "16px"
components:
  tool: {textColor: "{colors.dim}", rounded: "{rounded.control}", height: "36px"}
  source: {backgroundColor: "{colors.paper}", typography: "{typography.label}", padding: "0 32px 0 36px", height: "39px", rounded: "{rounded.control}"}
  period: {backgroundColor: "{colors.wash}", rounded: "{rounded.group}", padding: "{spacing.compact}"}
  period-selected: {backgroundColor: "{colors.ink}", textColor: "{colors.paper}", rounded: "{rounded.control}", height: "33px"}
  sample: {textColor: "{colors.rust}", padding: "2px 9px", rounded: "{rounded.badge}"}
  book: {width: "100%"}
---

# AskMirror

## Overview

**Creative North Star** “The conversation journal”

The journal opens with a question. “我是在向 AI 学习，还是在交代任务？” An open book gives both answers equal prominence. Exact counts sit close enough to check each share.

The GitHub cover uses illustrated book spines and the same two-tone mark. Inside the report, the open pages change with the reader’s data.

**Key Characteristics**

- Cream paper and fine rules
- Two facing percentages
- A book drawn from message counts

## Colors

Evergreen (leaf) marks learning on the left. Terracotta (rust) marks delegation on the right. The five chart colors follow the same order in every view. Questions (q) and corrections (c) use two greens, tasks (t) use orange, progress check-ins (status) use blue and other (o) uses gray. The sun above the book uses ochre.

**The color rule.** Keep the roles fixed when switching themes. Use the night palette in `askmirror/report.html` for dark paper and lighter lettering.

## Typography

The report embeds Newsreader (Folio) and a Noto Serif SC subset (Han). Use serif type for headings, percentages and totals. Set the percent sign at half size. English headings use tighter spacing and a lighter weight (570). System sans and tabular digits keep dates, labels and daily counts aligned.

## Layout

Center the journal at `min(1120px, 90vw)`. Give the book the middle 44% and the two shares equal space. A ruled strip separates the summary from the chart and its daily breakdown.

At 1160px or for 1,000 messages or more, the five counts and total wrap to three columns. At 690px the book moves above the paired shares and daily details move below the chart. At 530px each category count drops below its label.

## Elevation & Depth

Use a flat page with a tinted wash behind the summary strip and period controls. Fine lines divide sections. The book gets its depth from overlapping curves.

## Shapes

Keep sections square, controls gently rounded and category markers circular. Use thin outlined icons with round stroke ends.

## Components

- **Book.** Each side gains height and denser lines as its share grows. Show pale pages for an inactive side and dashes for both shares when the denominator is zero. Skip the unfolding animation with reduced motion.
- **Filters.** Pair the source selector with a segmented period control. Reverse ink and paper for the selected range. Keyboard focus uses an evergreen outline (2px) with an offset (3px).
- **Daily chart.** Selecting a stack updates the dated breakdown. Preserve arrow key navigation and show an outline on the selected stack in longer periods.

## Do's and Don'ts

- **Do** keep labels and counts readable without color or network access.
- **Do** mark synthetic data in public examples.
- **Don't** include Check-ins or Other in the two shares.
- **Don't** present a usage share as a measure of learning.
