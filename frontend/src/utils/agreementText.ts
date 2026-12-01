// Agreement wording + helpers shared by the on-screen document and the PDF.
import type { Agreement } from '../services/mockAgreements';

export type AgreementSection = { title: string; body: string };

export function formatAgreementDate(date: Date = new Date()): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}/${m}/${d}`;
}

/** "name (label: number)", leaving the brackets out when there is no number. */
export function partyWithRegNo(name: string, label: string, regNo?: string | null): string {
  const number = (regNo ?? '').trim();
  return number ? `${name} (${label}: ${number})` : name;
}

export function buildAgreementSections(
  agreement: Agreement,
  showQuantityInTotal = false
): AgreementSection[] {
  const total = showQuantityInTotal
    ? `${agreement.totalPrice} ريال سعودي / ${agreement.quantityKg} كجم`
    : `${agreement.totalPrice} ريال سعودي`;

  return [
    {
      title: 'أولاً: أطراف التعهد',
      body: `الطرف الأول (المزارع): ${partyWithRegNo(agreement.farmerName, 'رقم السجل الزراعي', agreement.farmerRegNo)} • الطرف الثاني (المشتري): ${partyWithRegNo(agreement.buyerName, 'رقم السجل التجاري', agreement.buyerRegNo)}`,
    },
    {
      title: 'ثانياً: موضوع التعهد',
      body: `المنتج: ${agreement.produceName} • الكمية: ${agreement.quantityKg} كجم • السعر: ${Number(agreement.pricePerUnit.toFixed(2))} ريال سعودي / كجم`,
    },
    {
      title: 'ثالثاً: قيمة التعهد',
      body: `إجمالي قيمة التعهد: ${total}`,
    },
    {
      title: 'رابعاً: التزامات الطرف الأول (المزارع)',
      body: '• توفير المنتج بالجودة المتفق عليها • تسليم الكمية المحددة • الالتزام بسلامة المنتج',
    },
    {
      title: 'خامساً: التزامات الطرف الثاني (المشتري)',
      body: '• دفع المبلغ المتفق عليه • استلام المنتج في الوقت المتفق عليه بين الطرفين • عدم رفض المنتج بدون سبب واضح',
    },
    {
      title: 'سادساً: إلغاء التعهد',
      body: 'يمكن إلغاء التعهد باتفاق الطرفين. في حال الإخلال بالشروط، يحق للطرف المتضرر اتخاذ الإجراء المناسب.',
    },
    {
      title: 'سابعاً: أحكام عامة',
      body: 'هذا التعهد ملزم للطرفين. تم الاتفاق برضا الطرفين دون إكراه',
    },
  ];
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

// HTML used to build the downloadable PDF.
export function buildAgreementHtml(
  agreement: Agreement,
  showQuantityInTotal = false
): string {
  const sections = buildAgreementSections(agreement, showQuantityInTotal)
    .map(
      (s) => `
      <div class="section">
        <div class="section-title">${escapeHtml(s.title)}</div>
        <div class="section-body">${escapeHtml(s.body)}</div>
      </div>`
    )
    .join('');

  return `<!DOCTYPE html>
<html dir="rtl" lang="ar">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
      body { font-family: Tahoma, Arial, sans-serif; color: #1F2937; padding: 32px; direction: rtl; }
      h1 { font-size: 22px; text-align: center; margin: 0 0 6px; }
      .date { text-align: center; color: #64748B; font-size: 13px; margin-bottom: 20px; }
      .section { border-top: 1px solid #E5E7EB; padding: 12px 0; }
      .section-title { font-weight: 700; font-size: 14px; margin-bottom: 6px; }
      .section-body { color: #475569; font-size: 13px; line-height: 1.8; }
      .brand { text-align: center; color: #94A3B8; font-size: 11px; margin-top: 28px; }
    </style>
  </head>
  <body>
    <h1>تعهد شراء منتجات زراعية</h1>
    <div class="date">تاريخ التعهد: ${escapeHtml(agreement.createdDate)}</div>
    ${sections}
    <div class="brand">وفرة</div>
  </body>
</html>`;
}

// Route params arrive as strings; this turns them into an Agreement.
export type AgreementParams = {
  requestId?: string;
  buyerName?: string;
  buyerRegNo?: string;
  produceName?: string;
  quantityKg?: string;
  totalPrice?: string;
};

export function agreementFromParams(
  params: AgreementParams,
  farmerName: string,
  createdDate: string = formatAgreementDate(),
  farmerRegNo: string = ''
): Agreement {
  const quantityKg = Number(params.quantityKg) || 0;
  const totalPrice = Number(params.totalPrice) || 0;

  return {
    requestId: params.requestId ?? '',
    createdDate,
    farmerName,
    farmerRegNo,
    buyerName: params.buyerName ?? '',
    buyerRegNo: params.buyerRegNo ?? '',
    produceName: params.produceName ?? '',
    quantityKg,
    pricePerUnit: quantityKg > 0 ? totalPrice / quantityKg : 0,
    totalPrice,
  };
}
