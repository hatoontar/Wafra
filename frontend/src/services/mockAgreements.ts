// TODO: replace with real API calls once backend is ready
export type Agreement = {
  requestId: string;
  createdDate: string;
  farmerName: string;
  buyerName: string;
  /** Agricultural registration number of the farmer; empty when not filled in. */
  farmerRegNo?: string;
  /** Commercial registration number of the buyer. */
  buyerRegNo?: string;
  produceName: string;
  quantityKg: number;
  pricePerUnit: number;
  totalPrice: number;
};

const agreements = new Map<string, Agreement>();

export function hasAgreement(requestId: string): boolean {
  return agreements.has(requestId);
}

export function getAgreement(requestId: string): Agreement | undefined {
  return agreements.get(requestId);
}

export function createAgreement(agreement: Agreement): void {
  agreements.set(agreement.requestId, agreement);
}