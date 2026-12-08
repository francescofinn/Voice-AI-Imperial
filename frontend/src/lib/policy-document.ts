import { sourceHref } from "./conversation";

export type PolicyDocument = {
  title: string;
  url: string;
  metadata?: string;
  viewerPage?: number;
};

export function resolvePolicyDocument(document: PolicyDocument) {
  const href = sourceHref(document.url);
  if (!href) return undefined;

  const url = new URL(href);
  const imperialHost = url.hostname === "imperial.ac.uk" || url.hostname.endsWith(".imperial.ac.uk");
  const isPdf = /\.pdf$/i.test(url.pathname);
  const page = document.viewerPage;
  // A printed page label can differ from the browser's one-based PDF page index.
  if (isPdf && !url.hash && page !== undefined && Number.isSafeInteger(page) && page > 0) {
    url.hash = `page=${page}`;
  }
  return { href: url.href, preview: isPdf && imperialHost };
}
