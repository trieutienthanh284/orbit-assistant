import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Markdown } from "./markdown";

describe("Markdown rút gọn", () => {
  it("đậm, nghiêng, link, danh sách", () => {
    const { container } = render(<Markdown source={"**Venus** đã *nhận*\n\n- một\n- hai\n\n[Mở](https://example.com)"} />);
    expect(container.querySelector("strong")?.textContent).toBe("Venus");
    expect(container.querySelector("em")?.textContent).toBe("nhận");
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(screen.getByRole("link", { name: "Mở" }).getAttribute("href")).toBe("https://example.com");
  });
  it("không chèn HTML thô", () => {
    const { container } = render(<Markdown source={"<img src=x onerror=alert(1)>"} />);
    expect(container.querySelector("img")).toBeNull();
  });
  it("chỉ chấp nhận link http(s)", () => {
    const { container } = render(<Markdown source={"[x](javascript:alert(1))"} />);
    expect(container.querySelector("a")).toBeNull();
  });
});
