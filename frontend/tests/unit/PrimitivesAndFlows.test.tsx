import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom";
import { describe, it, expect, vi } from "vitest";
import { ReviewSenseLogo } from "@/components/Logo";
import { Badge, Button, formatCoverageBadge } from "@/components/ui/Primitives";
import { detectMarketplaceFromInput, filtersToQuery } from "@/lib/api";

describe("ReviewSense Consumer UI & API Helpers", () => {
  it("renders ReviewSenseLogo without legacy 2.0 branding", () => {
    render(<ReviewSenseLogo variant="full" />);
    expect(screen.getByText(/Review/i)).toBeInTheDocument();
    expect(screen.queryByText(/2\.0/)).not.toBeInTheDocument();
  });

  it("renders Badge and Button interaction handlers cleanly", () => {
    const onClick = vi.fn();
    render(
      <div>
        <Badge tone="positive">Live ready</Badge>
        <Button variant="primary" onClick={onClick}>
          Analyze
        </Button>
      </div>
    );
    expect(screen.getByText("Live ready")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Analyze" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("detects all four supported marketplaces and serializes filters", () => {
    expect(detectMarketplaceFromInput("https://www.amazon.in/dp/B0D812G7FL")).toBe("amazon_in");
    expect(detectMarketplaceFromInput("https://www.flipkart.com/p/itm123?pid=MOB123")).toBe("flipkart");
    expect(detectMarketplaceFromInput("https://www.myntra.com/tshirts/hrx/test/2275365/buy")).toBe("myntra");
    expect(detectMarketplaceFromInput("https://www.meesho.com/trendy-kurti/p/czpvm")).toBe("meesho");
    expect(detectMarketplaceFromInput("https://evil.com/dp/123")).toBeNull();
    expect(filtersToQuery({ rating: 5, sentiment: "positive", aspect: "camera" })).toBe(
      "?rating=5&sentiment=positive&aspect=camera"
    );
  });

  it("maps sample coverage tiers to clear consumer labels", () => {
    expect(formatCoverageBadge("very_limited").label).toContain("Very small sample");
    expect(formatCoverageBadge("large").label).toContain("Large sample");
  });
});
