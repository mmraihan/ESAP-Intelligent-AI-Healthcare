/**
 * "Powered by ESAP AI": the company credit shown in every product footer —
 * the public site footer, the sign-in / sign-up side panel, and the bottom of
 * the app's left rail. ESAP is the company; the product name stays Rasdiya.
 * The brand stays in Latin script in Arabic too, isolated so it reads correctly
 * inside right-to-left text.
 */
import { t } from "@/i18n";
import { cx } from "@/components/ui/primitives";

export const ESAP_SITE = "https://www.esap.ai/en";

export function PoweredBy({ className }: { className?: string }) {
  return (
    <a className={cx("powered-by", className)} href={ESAP_SITE} target="_blank" rel="noopener noreferrer">
      {t("Powered by")}&nbsp;<bdi lang="en">ESAP AI</bdi>
    </a>
  );
}
