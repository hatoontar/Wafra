// ---- MOCK AUTH SERVICE ----
// Stand-in for the real backend. Every function mirrors the shape a real
// API call would have (async, can succeed/throw), so swapping in real
// fetch() calls later means changing only what's INSIDE these functions —
// the screens that call them won't need to change.

type MockUser = {
  email: string;
  password: string;
  name: string;
  phone: string;
  registrationNumber?: string;
};

// Seeded test account — log in with this immediately, no setup needed.
let mockUsers: MockUser[] = [
  {
    email: 'farmer@test.com',
    password: 'Test@1234',
    name: 'أحمد',
    phone: '0501234567',
    registrationNumber: '1010123456',
  },
];

// In-memory OTP store: email -> code
const pendingOtps: Record<string, string> = {};

const FIXED_OTP = '1234'; // always "1234" in mock mode, so it's easy to test

function delay(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function login(email: string, password: string) {
  await delay(400); // simulates network latency

  const user = mockUsers.find(
    (u) => u.email.toLowerCase() === email.trim().toLowerCase()
  );

  if (!user) {
    throw new Error('لا يوجد حساب مرتبط بهذا البريد الإلكتروني');
  }
  if (user.password !== password) {
    throw new Error('كلمة المرور غير صحيحة');
  }

  return { email: user.email, name: user.name };
}

export async function requestPasswordReset(email: string) {
  await delay(400);

  const user = mockUsers.find(
    (u) => u.email.toLowerCase() === email.trim().toLowerCase()
  );
  if (!user) {
    throw new Error('لا يوجد حساب مرتبط بهذا البريد الإلكتروني');
  }

  pendingOtps[email.trim().toLowerCase()] = FIXED_OTP;

  // No real email is sent in mock mode — log it so you can see it while testing.
  console.log(`[MOCK] OTP for ${email}: ${FIXED_OTP}`);

  return true;
}

export async function verifyOtp(email: string, otp: string) {
  await delay(300);

  const storedOtp = pendingOtps[email.trim().toLowerCase()];
  if (!storedOtp || storedOtp !== otp) {
    throw new Error('رمز التحقق غير صحيح');
  }

  return true;
}

export async function resetPassword(
  email: string,
  otp: string,
  newPassword: string
) {
  await delay(400);

  const storedOtp = pendingOtps[email.trim().toLowerCase()];
  if (!storedOtp || storedOtp !== otp) {
    throw new Error('رمز التحقق غير صحيح أو منتهي الصلاحية');
  }

  const userIndex = mockUsers.findIndex(
    (u) => u.email.toLowerCase() === email.trim().toLowerCase()
  );
  if (userIndex === -1) {
    throw new Error('لا يوجد حساب مرتبط بهذا البريد الإلكتروني');
  }

  mockUsers[userIndex] = {
    ...mockUsers[userIndex],
    password: newPassword,
  };

  delete pendingOtps[email.trim().toLowerCase()];

  return true;
}

// "0501234567", "+966 50 123 4567" and "501234567" all count as the same number
function normalizePhone(phone: string) {
  return phone.replace(/\s/g, '').replace(/^(\+?966|0)/, '');
}

export type RegisterData = {
  name: string;
  email: string;
  phone: string;
  registrationNumber?: string;
  password: string;
};

export async function register(data: RegisterData) {
  await delay(400);

  const email = data.email.trim().toLowerCase();
  const phone = normalizePhone(data.phone);
  const regNo = data.registrationNumber?.trim();

  const duplicate = mockUsers.some(
    (u) =>
      u.email.toLowerCase() === email ||
      normalizePhone(u.phone) === phone ||
      (regNo && u.registrationNumber === regNo)
  );

  if (duplicate) {
    throw Object.assign(
      new Error('البريد الإلكتروني أو رقم الجوال أو رقم التسجيل مستخدم مسبقًا'),
      { code: 'DUPLICATE_DATA' }
    );
  }

  mockUsers.push({
    email,
    password: data.password,
    name: data.name.trim(),
    phone: data.phone.trim(),
    registrationNumber: regNo,
  });

  return { email, name: data.name.trim() };
}