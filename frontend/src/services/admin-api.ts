/**
 * All admin screens get their data through this file, same pattern as
 * buyer-api.ts: real backend first, mock fallback only if it fails.
 */

import { API_BASE_URL } from '@/constants/api';
import { ApiError, getCachedUser, getCurrentUser, getToken } from '@/services/authApi';

/** The logged-in admin's email, for the admin_email column on writes. */
async function currentAdminEmail(): Promise<string> {
  const cached = getCachedUser();
  if (cached?.role === 'admin') return cached.email;
  try {
    const user = await getCurrentUser();
    return user.role === 'admin' ? user.email : '';
  } catch {
    return '';
  }
}

/** `Authorization: Bearer <token>` header, built from authApi.ts's SecureStore token. */
async function authHeader(): Promise<Record<string, string>> {
  const token = await getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/**
 * If the response is 401/403, throw ApiError instead of letting it fall
 * through to the mock fallback below.
 */
async function throwIfAuthError(response: Response): Promise<void> {
  if (response.status !== 401 && response.status !== 403) return;
  const code = response.status === 401 ? 'UNAUTHORIZED' : 'FORBIDDEN';
  let message =
    response.status === 401
      ? 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى'
      : 'لا تملك صلاحية تنفيذ هذا الإجراء';
  try {
    const data = await response.clone().json();
    message = data?.detail ?? message;
  } catch {
    // Body wasn't JSON — keep the default message.
  }
  throw new ApiError(code, response.status, message);
}

// Mock list for now — used only if the real /crops/ request fails.
const MOCK_CROP_OPTIONS = ['طماطم', 'خيار', 'بصل', 'تمر', 'قمح', 'ذرة'];

/** Fake delay so a mock response feels like a real network call. */
function mockNetworkDelay<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), 600));
}

/** Gets every crop name registered in the system, for the crop picker on
 * the "إضافة تعليمات العناية" screen (Figure 98). */
export async function fetchCrops(): Promise<string[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/crops/`);
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to fetch crops: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return mockNetworkDelay(MOCK_CROP_OPTIONS);
  }
}

export type PickedDatasetFile = {
  uri: string;
  name: string;
};

/**
 * Uploads a CSV dataset, from the "رفع الملف" button (Figure 95). The
 * backend now auto-detects which dataset this is from its own column
 * structure, so no dataset_type field is sent — only the file and the
 * admin's email. A successful response may include the detected
 * dataset_type ("category" | "crop"), for the modal to show the admin.
 */
export async function uploadDataset(
  file: PickedDatasetFile,
): Promise<{ success: boolean; dataset_type?: string; stage?: string; message?: string }> {
  // No mock fallback: an admin upload is a real write with real
  // consequences (forecasts get regenerated from it), so a failed or
  // unreachable request must be reported as a failure, never shown to the
  // admin as a fake success.
  const formData = new FormData();
  // Expo SDK 56+'s global fetch only accepts a string, a real Blob, or an
  // object exposing bytes() as a FormData part — the classic RN
  // { uri, name, type } shape throws "Unsupported FormDataPart
  // implementation" at request-build time (never reaches the network).
  const fileBlob = await (await fetch(file.uri)).blob();
  formData.append('file', fileBlob, file.name);
  formData.append('admin_email', await currentAdminEmail());
  const response = await fetch(`${API_BASE_URL}/datasets/upload/`, {
    method: 'POST',
    headers: await authHeader(),
    body: formData,
  });
  await throwIfAuthError(response);

  // A failed validation/pipeline run still answers with a real JSON body
  // (success/dataset_type/stage/message) on 422 — only throw a generic
  // error if the body isn't that shape (a real network/server failure).
  const data = await response.json().catch(() => null);
  if (data === null || typeof data.success !== 'boolean') {
    throw new Error(`Failed to upload dataset: ${response.status}`);
  }
  return data;
}

export type CropCareInstructionsInput = {
  crop: string;
  instructions: string[];
};

/** Saves one crop's care instructions, from the "حفظ التعليمات" button (Figure 98). */
export async function saveCropCareInstructions(
  input: CropCareInstructionsInput,
): Promise<{ success: boolean }> {
  try {
    const response = await fetch(`${API_BASE_URL}/crop-care/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(await authHeader()) },
      body: JSON.stringify({ ...input, admin_email: await currentAdminEmail() }),
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to save crop care instructions: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] saving crop care instructions:', input);
    return mockNetworkDelay({ success: true });
  }
}
