/** Copies an invite link; without a clipboard (plain-HTTP page) it shows the link to copy by hand. */
export async function copyLink(link: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(link);
    return true;
  } catch {
    window.prompt("Copy this link:", link);
    return false;
  }
}
