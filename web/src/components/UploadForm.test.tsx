import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readHistory } from "@/lib/history";
import { UploadForm, fileProblem, jdProblem } from "./UploadForm";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const pdf = () => new File(["%PDF-1.7 fictional"], "cv.pdf", { type: "application/pdf" });
const longJd = "We need a backend engineer with Python and PostgreSQL. ".repeat(5);

beforeEach(() => {
  push.mockReset();
  window.localStorage.clear();
});
afterEach(() => vi.unstubAllGlobals());

function fill(file: File | null, jd: string) {
  const fileInput = screen.getByLabelText("Your CV");
  if (file) fireEvent.change(fileInput, { target: { files: [file] } });
  fireEvent.change(screen.getByLabelText("Job description"), { target: { value: jd } });
}

describe("UploadForm", () => {
  it("shows a live character count and keeps submit disabled until valid", () => {
    render(<UploadForm />);
    const submit = screen.getByRole("button", { name: "Check the fit" });
    expect(submit).toBeDisabled();
    expect(screen.getByTestId("jd-counter")).toHaveTextContent("0 / 20,000");

    fill(pdf(), "too short");
    expect(screen.getByTestId("jd-counter")).toHaveTextContent("9 / 20,000");
    expect(screen.getByText("191 more characters needed.")).toBeInTheDocument();
    expect(submit).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Job description"), { target: { value: longJd } });
    expect(submit).toBeEnabled();
  });

  it("shows the limits up front", () => {
    render(<UploadForm />);
    expect(screen.getByText(/PDF up to 5 MB/)).toBeInTheDocument();
    expect(screen.getByText(/200 to 20,000 characters/)).toBeInTheDocument();
    expect(screen.getByText(/5 analyses per hour/)).toBeInTheDocument();
  });

  it("uploads, remembers the delete token and opens the analysis", async () => {
    const fetcher = vi.fn(async () => Response.json({ id: "abc", deleteToken: "secret" }, { status: 202 }));
    vi.stubGlobal("fetch", fetcher);
    render(<UploadForm />);
    fill(pdf(), longJd);

    fireEvent.click(screen.getByRole("button", { name: "Check the fit" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/analyses/abc"));
    expect(readHistory()[0]).toMatchObject({ id: "abc", deleteToken: "secret" });
  });

  it("shows the API's error and lets the user try again", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Response.json({ detail: "The CV must be a PDF file." }, { status: 415 })));
    render(<UploadForm />);
    fill(pdf(), longJd);

    fireEvent.click(screen.getByRole("button", { name: "Check the fit" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The CV must be a PDF file.");
    expect(screen.getByRole("button", { name: "Check the fit" })).toBeEnabled();
    expect(push).not.toHaveBeenCalled();
  });

  it("says when the API is down", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("fetch failed"))));
    render(<UploadForm />);
    fill(pdf(), longJd);
    fireEvent.click(screen.getByRole("button", { name: "Check the fit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The API is not reachable");
  });
});

describe("client checks", () => {
  it("fileProblem", () => {
    expect(fileProblem(null)).toBeNull();
    expect(fileProblem(pdf())).toBeNull();
    expect(fileProblem(new File(["x"], "cv.docx", { type: "application/msword" }))).toBe("Choose a PDF file.");
    const big = new File([new Uint8Array(5 * 1024 * 1024 + 1)], "big.pdf", { type: "application/pdf" });
    expect(fileProblem(big)).toMatch(/limit is 5 MB/);
  });

  it("jdProblem", () => {
    expect(jdProblem(0)).toBeNull();
    expect(jdProblem(150)).toBe("50 more characters needed.");
    expect(jdProblem(200)).toBeNull();
    expect(jdProblem(20_000)).toBeNull();
    expect(jdProblem(21_500)).toBe("1,500 characters over the limit.");
  });
});
