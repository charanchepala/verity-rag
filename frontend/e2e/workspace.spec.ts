import { expect, test } from "@playwright/test";
import { resolve } from "node:path";

test("an owned PDF yields cited answers, safe fallback and persistent history", async ({ page, browser, baseURL }) => {
  const prefix = process.env.VERITY_E2E_PREFIX;
  if (!prefix) throw new Error("Start the browser suite with backend/run_browser_e2e.py.");
  const email = `${prefix}-owner@example.test`;
  const password = "Playwright isolated account only";
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Answers backed by your documents." })).toBeVisible();
  await page.goto("/workspace");
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole("link", { name: "Create an account" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  const registrationResponse = page.waitForResponse((response) =>
    response.url().endsWith("/api/auth/register") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Create account" }).click();
  expect((await registrationResponse).status()).toBe(201);
  await expect(page.getByRole("heading", { name: "Workspace overview" })).toBeVisible();

  await page.getByRole("link", { name: "Documents", exact: true }).click();
  await page.locator('input[type="file"]').setInputFiles(resolve("../backend/test_data/verity_knowledge_base.pdf"));
  await expect(page.getByText("verity_knowledge_base.pdf is indexed and ready for chat.")).toBeVisible();
  await page.getByRole("link", { name: "Chat", exact: true }).click();
  await expect(page).toHaveURL(/\/workspace\/chat\?document=/);
  const documentId = new URL(page.url()).searchParams.get("document");
  expect(documentId).toBeTruthy();
  await page.getByRole("button", { name: "New conversation" }).click();
  await expect(page.getByRole("heading", { name: "New Chat" })).toBeVisible();
  const conversationUrl = page.url();
  const sessionId = new URL(conversationUrl).searchParams.get("session");
  expect(sessionId).toBeTruthy();

  const supported = "What does authorization determine?";
  const unsupported = "What is the serial number of the rover's laser altimeter?";
  await page.getByRole("textbox", { name: "Question" }).fill(supported);
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.getByText("Verified", { exact: true })).toBeVisible({ timeout: 90_000 });
  const citation = page.locator("a.citation").first();
  await expect(citation).toBeVisible();
  await citation.click();
  await expect(page.locator(".source-card[open]")).toBeVisible();
  if (process.env.VERITY_E2E_SCREENSHOT) {
    await page.screenshot({
      path: "test-results/workspace.png", fullPage: true,
      style: ".sidebar-account > span { visibility: hidden; }",
    });
  }

  if (process.env.VERITY_E2E_LIVE === "1") {
    await new Promise((resolve) => setTimeout(resolve, 65_000));
  }
  await page.getByRole("textbox", { name: "Question" }).fill(unsupported);
  await page.getByRole("button", { name: "Ask question" }).click();
  await expect(page.getByText(/^(Insufficient evidence|Verification rejected)$/)).toBeVisible({ timeout: 90_000 });
  const history = await page.request.get(`/api/chat/sessions/${sessionId}/messages`);
  expect(history.ok()).toBeTruthy();
  const items = (await history.json()).items;
  expect(items).toHaveLength(4);
  expect(items[1].rag_metadata.sources.length).toBeGreaterThan(0);
  expect(items[3].rag_metadata.sources).toEqual([]);

  await page.reload();
  await expect(page.getByText(supported, { exact: true })).toBeVisible();
  await expect(page.getByText(unsupported, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Rename conversation" }).click();
  await page.getByRole("textbox", { name: "Conversation title" }).fill("Authorization research");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Authorization research" })).toBeVisible();
  if (process.env.VERITY_E2E_SCREENSHOT) {
    await page.setViewportSize({ width: 390, height: 844 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await page.screenshot({
      path: "test-results/workspace-mobile.png", fullPage: true,
      style: ".sidebar-account > span { visibility: hidden; }",
    });
    await page.setViewportSize({ width: 1280, height: 720 });
  }
  await page.getByRole("link", { name: "Overview" }).click();
  await expect(page.getByRole("link", { name: "Authorization research" })).toBeVisible();
  await page.getByRole("link", { name: "Evaluation" }).click();
  await expect(page.getByRole("heading", { name: "No saved evaluations" })).toBeVisible();
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByRole("main").getByText(email, { exact: true })).toBeVisible();
  await page.getByLabel("Theme").selectOption("light");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByLabel("Theme").selectOption("dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");

  const outsider = await browser.newContext({ baseURL });
  try {
    const registration = await outsider.request.post("/api/auth/register", {
      headers: { "X-Verity-Client": "web" }, data: { email: `${prefix}-other@example.test`, password },
    });
    expect(registration.status()).toBe(201);
    expect((await outsider.request.get(`/api/documents/${documentId}`)).status()).toBe(404);
    expect((await outsider.request.get(`/api/chat/sessions/${sessionId}/messages`)).status()).toBe(404);
    expect((await outsider.request.delete(`/api/documents/${documentId}`, {
      headers: { "X-Verity-Client": "web" },
    })).status()).toBe(404);
  } finally { await outsider.close(); }

  await page.getByRole("link", { name: "Documents", exact: true }).click();
  await page.getByRole("button", { name: "Delete verity_knowledge_base.pdf" }).click();
  await page.getByRole("button", { name: "Remove document", exact: true }).click();
  await expect(page.getByText("Delete conversations linked to this document first.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.getByRole("link", { name: "Sign in" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Workspace overview" })).toBeVisible();
  await page.goto(conversationUrl);
  await expect(page.getByRole("heading", { name: "Authorization research" })).toBeVisible();
  await page.getByRole("button", { name: "Delete conversation", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete conversation", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Choose a conversation" })).toBeVisible();
  await page.getByRole("link", { name: "Documents", exact: true }).click();
  await page.getByRole("button", { name: "Delete verity_knowledge_base.pdf" }).click();
  await page.getByRole("button", { name: "Remove document", exact: true }).click();
  await expect(page.getByText("Your library is empty.")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
