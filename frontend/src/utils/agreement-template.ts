import type { BuyerOrderRequest } from '@/data/buyer-mock-data';
import type { AgreementTemplateDto } from '@/services/buyer-api';
import { partyWithRegNo } from '@/utils/agreementText';

// Fallback text, used only if the real template hasn't loaded yet.
export const DEFAULT_PLEDGE_TITLE = 'تعهد شراء منتجات زراعية';

export const DEFAULT_FARMER_OBLIGATIONS = [
  'توفير المنتج بالجودة المتفق عليها',
  'تسليم الكمية المحددة',
  'الالتزام بسلامة المنتج',
];

export const DEFAULT_BUYER_OBLIGATIONS = [
  'دفع المبلغ المتفق عليه',
  'استلام المنتج في الوقت المتفق عليه بين الطرفين',
  'عدم رفض المنتج بدون سبب واضح',
];

export const DEFAULT_CANCELLATION_TEXT =
  'يمكن إلغاء التعهد باتفاق الطرفين. في حال الإخلال بالشروط، يحق للطرف المتضرر اتخاذ الإجراء المناسب';

export const DEFAULT_LEGAL_TERMS_TEXT =
  'هذا التعهد ملزم للطرفين. تم الاتفاق برضا الطرفين دون إكراه';

/** The price of one unit (e.g. 5 for "5 SAR/kg"), worked out from the order's total and quantity. */
export function formatUnitPrice(totalPrice: number, quantity: number): string {
  if (!quantity || quantity <= 0) return '0';
  return String(Number((totalPrice / quantity).toFixed(2)));
}

/** The pledge terms, in the shape the "عرض التعهد" screen renders. */
export type AgreementTerms = {
  title: string;
  farmerObligations: string[];
  buyerObligations: string[];
  cancellationText: string;
  legalTermsText: string;
};

export const DEFAULT_AGREEMENT_TERMS: AgreementTerms = {
  title: DEFAULT_PLEDGE_TITLE,
  farmerObligations: DEFAULT_FARMER_OBLIGATIONS,
  buyerObligations: DEFAULT_BUYER_OBLIGATIONS,
  cancellationText: DEFAULT_CANCELLATION_TEXT,
  legalTermsText: DEFAULT_LEGAL_TERMS_TEXT,
};

/**
 * The DB stores terms as one free-text field, not a list, so this splits
 * it into bullet items. Tries newlines first, then "•".
 */
function splitIntoItems(text: string): string[] {
  const byLine = text.split('\n').map((line) => line.trim()).filter(Boolean);
  if (byLine.length > 1) return byLine;

  const byBullet = text.split('•').map((item) => item.trim()).filter(Boolean);
  if (byBullet.length > 1) return byBullet;

  return text.trim() ? [text.trim()] : [];
}

/** Converts the raw API response into the shape the screen renders. */
export function toAgreementTerms(dto: AgreementTemplateDto): AgreementTerms {
  return {
    title: dto.title || DEFAULT_PLEDGE_TITLE,
    farmerObligations: splitIntoItems(dto.terms_farmer),
    buyerObligations: splitIntoItems(dto.terms_buyer),
    cancellationText: dto.cancellation_policy,
    legalTermsText: dto.legal_terms,
  };
}

/** Builds the pledge as an HTML string, for `expo-print` to turn into a PDF. */
export function buildAgreementHtml(
  order: BuyerOrderRequest,
  buyerOrgName: string,
  terms: AgreementTerms,
  buyerRegNo = '',
): string {
  const bulletLine = (items: string[]) => items.join(' • ');

  return `
    <html dir="rtl" lang="ar">
      <head>
        <meta charset="utf-8" />
        <style>
          body { font-family: Arial, sans-serif; padding: 24px; color: #1A1F1C; }
          h1 { font-size: 20px; color: #2E7D32; }
          h2 { font-size: 15px; margin-top: 20px; margin-bottom: 6px; }
          p { font-size: 13px; line-height: 1.8; }
          .date { color: #6B7280; font-size: 12px; }
        </style>
      </head>
      <body>
        <h1>📄 ${terms.title}</h1>
        <p class="date">تاريخ التعهد: ${order.agreementDate ?? ''}</p>

        <h2>أولاً: أطراف التعهد</h2>
        <p>الطرف الأول (المزارع): ${partyWithRegNo(order.farmName, 'رقم السجل الزراعي', order.farmRegNo)} • الطرف الثاني (المشتري): ${partyWithRegNo(buyerOrgName, 'رقم السجل التجاري', buyerRegNo)}</p>

        <h2>ثانياً: موضوع التعهد</h2>
        <p>المنتج: ${order.produceName} • الكمية: ${order.quantity} ${order.unit} • السعر: ${formatUnitPrice(order.totalPrice, order.quantity)} ريال سعودي / ${order.unit}</p>

        <h2>ثالثاً: قيمة التعهد</h2>
        <p>إجمالي قيمة التعهد: ${order.totalPrice} ريال سعودي / ${order.quantity} ${order.unit}</p>

        <h2>رابعاً: التزامات الطرف الأول (المزارع)</h2>
        <p>${bulletLine(terms.farmerObligations)}</p>

        <h2>خامساً: التزامات الطرف الثاني (المشتري)</h2>
        <p>${bulletLine(terms.buyerObligations)}</p>

        <h2>سادساً: إلغاء التعهد</h2>
        <p>${terms.cancellationText}</p>

        <h2>سابعاً: أحكام عامة</h2>
        <p>${terms.legalTermsText}</p>
      </body>
    </html>
  `;
}
