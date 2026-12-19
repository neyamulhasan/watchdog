import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { StatusBadge } from "@/components/StatusBadge";
import { AuthProvider } from "@/lib/auth";
import { LoginPage } from "@/pages/LoginPage";

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      me: vi.fn().mockRejectedValue(new Error("Unauthorized")),
    },
  };
});

describe("StatusBadge", () => {
  it("renders operational and down labels", () => {
    render(
      <div>
        <StatusBadge status="operational" />
        <StatusBadge status="down" />
      </div>,
    );
    expect(screen.getByText("Operational")).toBeInTheDocument();
    expect(screen.getByText("Down")).toBeInTheDocument();
  });
});

describe("LoginPage", () => {
  it("renders one-click demo option and sign-in form", () => {
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>,
    );
    expect(screen.getByRole("button", { name: /explore live demo/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });
});
