import { readFileSync } from "node:fs";

interface ContractField {
  maxLength?: number;
  anyOf?: { maxLength?: number }[];
}

/** The longest text the API's own document allows in a field of one of its schemas. */
export function longest(schema: string, field: string): number | undefined {
  const document = JSON.parse(readFileSync("../tests/contract/openapi.json", "utf-8")) as {
    components: { schemas: Record<string, { properties: Record<string, ContractField> }> };
  };
  const found = document.components.schemas[schema].properties[field];
  return found.maxLength ?? found.anyOf?.find(({ maxLength }) => maxLength)?.maxLength;
}
