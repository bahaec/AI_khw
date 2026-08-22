// ISO 3166-1 alpha-2 (or "eu") -> small flag image via flagcdn.com.
// Agents without a country (regions, institutions minus the EU, economic /
// human-system / crisis / builder agents) simply have no iso2 and render
// their kind's color dot instead -- see WorldMap.jsx.
export function flagUrl(iso2, width = 40) {
  if (!iso2) return null;
  return `https://flagcdn.com/w${width}/${iso2.toLowerCase()}.png`;
}
