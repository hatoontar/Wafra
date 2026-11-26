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

export type DatasetType = 'category' | 'crop';

export type UploadDatasetResult =
  | { success: true; dataset_type: DatasetType; message: string }
  | { success: false; dataset_type: DatasetType; stage: string; message: string };

/**
 * Uploads a CSV dataset, from the "رفع الملف" button (Figure 95). Runs the
 * matching forecasting pipeline on the backend, which can take close to a
 * minute and a half for the crop-requests dataset — no timeout is set here
 * so the request is allowed to run that long.
 *
 * Unlike other admin-api.ts functions, this one has no mock fallback: a
 * failed or unreachable upload must be reported as a failure, not shown as
 * a false success.
 */
export async function uploadDataset(
  file: PickedDatasetFile,
  datasetType: DatasetType,
): Promise<UploadDatasetResult> {
  const formData = new FormData();
  formData.append('file', { uri: file.uri, name: file.name, type: 'text/csv' } as unknown as Blob);
  formData.append('admin_email', await currentAdminEmail());
  formData.append('dataset_type', datasetType);
  const response = await fetch(`${API_BASE_URL}/datasets/upload/`, {
    method: 'POST',
    headers: await authHeader(),
    body: formData,
  });
  await throwIfAuthError(response);

  // A failed pipeline run still answers with a real JSON body
  // (success/dataset_type/stage/message) on a non-2xx status, which the
  // modal needs to show — only throw if the body isn't that shape.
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
