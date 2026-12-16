import React, { Suspense } from "react";
import { WorkspaceShell } from "@/features/workspace/WorkspaceShell";

export default function WorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-canvas p-8 text-sm text-muted">
          Loading ReviewSense workspace...
        </div>
      }
    >
      <WorkspaceShell />
    </Suspense>
  );
}
