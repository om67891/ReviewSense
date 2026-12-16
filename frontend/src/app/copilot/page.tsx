import { redirect } from "next/navigation";

export default function CopilotRedirectPage() {
  redirect("/workspace?tab=results");
}
