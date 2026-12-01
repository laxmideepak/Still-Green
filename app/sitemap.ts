import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";

// Every public page. Add a line here when a page is added under app/.
const PAGES = ["/", "/setup", "/start", "/dashboard", "/privacy"];

export default function sitemap(): MetadataRoute.Sitemap {
  return PAGES.map((path) => ({ url: `${SITE_URL}${path}` }));
}
