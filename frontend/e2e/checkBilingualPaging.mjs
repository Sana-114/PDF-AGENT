import assert from "node:assert/strict";
import { waitForPaintedPdfPage } from "./pdfRenderReady.mjs";

// Use with a completed translation. Alternate panes to exercise both wheel handlers.
export async function checkBilingualPaging(page, reader, pageCount) {
  const pdf = reader.locator(".pdf-reader-viewport");
  const translation = reader.locator(".pdf-bilingual-pane");
  const toggle = reader.getByLabel("滚轮连翻");
  assert.equal(await toggle.isChecked(), false);
  await toggle.check();
  for (const direction of [1, -1]) {
    const end = direction === 1 ? pageCount : 1;
    for (let current = direction === 1 ? 1 : pageCount; current !== end; current += direction) {
      const pane = current % 2 ? translation : pdf;
      const next = current + direction;
      // Wait for the wheel cooldown, then issue a fresh gesture at the boundary.
      await page.waitForTimeout(700);
      await pane.evaluate((el, d) => { el.scrollTop = d > 0 ? el.scrollHeight : 0; }, direction);
      await page.waitForTimeout(200);
      const box = await pane.boundingBox();
      await page.mouse.move(box.x + 100, box.y + box.height / 2);
      await page.mouse.wheel(0, 120 * direction);
      await waitForPaintedPdfPage(reader, next);
      await translation.getByText(`第 ${next} 页译文`, { exact: true }).waitFor();
      await translation.locator(".pdf-bilingual-segments article").first().waitFor();
      await page.waitForTimeout(400);
      for (const side of [pdf, translation]) {
        const gap = await side.evaluate((el, d) =>
          d > 0 ? el.scrollTop : el.scrollHeight - el.clientHeight - el.scrollTop, direction);
        assert.ok(Math.abs(gap) < 2, `${current} → ${next} ${side === pdf ? "PDF" : "translation"} gap ${gap}px`);
      }
    }
  }
  await toggle.uncheck();
}
