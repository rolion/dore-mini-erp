export interface ServiceRef {
  id: string;
  name: string;
  price: string;
  active: boolean;
}

export interface ConditionRule {
  condition: string;
  name: string;
  abbr: string;
  color: string;
  /** `false` en los estados sin indicación de servicio (sano, ausente). */
  treatable: boolean;
  default_service: ServiceRef | null;
  alternatives: ServiceRef[];
}

export interface ServiceDefaults {
  conditions: ConditionRule[];
}

export interface RuleInput {
  condition: string;
  default_service_id: string | null;
  alternative_service_ids: string[];
}
