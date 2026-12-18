/** Spec 04 AC-18: the Download screen offers the reproducible script. */
import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { ExecutionLog } from "@/lib/api/client";
import { session } from "@/test/fixtures";
import { DoneScreen } from "./RunScreen";

const log = { session_id: session.id, status: "completed", steps: [] } as unknown as ExecutionLog;

describe("Spec 04 download screen", () => {
  test("test_rv_ac18_python_script_link", () => {
    render(<DoneScreen session={{ ...session, state: "executed" }} log={log} charts={null} />);
    const link = screen.getByRole("link", { name: /python script/i });
    expect(link).toHaveAttribute("href", `/api/v1/sessions/${session.id}/reproduce.py`);
    expect(link).toHaveAttribute("download");
  });
});
