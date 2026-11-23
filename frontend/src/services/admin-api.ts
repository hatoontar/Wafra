/**
 * This file is the ONE place the admin screens go through to get data.
 * Same pattern as buyer-api.ts: every function below calls the real Django
 * backend, falling back to mock data/success only if the request fails
 * (network error, non-2xx), so the screens keep working even if the
 * backend is unreachable.
 */

import { API_BASE_URL } from '@/constants/api';
import { AuthError, authHeader, getStoredUser, throwIfAuthError } from '@/services/auth-api';

/** The logged-in admin's email, for the admin_email column on writes. */
async function currentAdminEmail(): Promise<string> {
  const user = await getStoredUser();
  return user?.email ?? '';
}

// Mock list for now — used only if the real /crops/ request fails.
const MOCK_CROP_OPTIONS = ['طماطم', 'خيار', 'بصل', 'تمر', 'قمح', 'ذرة'];

/** Pretends to be a network request, so switching to a real `fetch` later feels the same. */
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
    if (err instanceof AuthError) throw err;
    return mockNetworkDelay(MOCK_CROP_OPTIONS);
  }
}

export type PickedDatasetFile = {
  uri: string;
  name: string;
};

/** Uploads a CSV dataset, from the "رفع الملف" button (Figure 95). */
export async function uploadDataset(file: PickedDatasetFile): Promise<{ success: boolean }> {
  try {
    const formData = new FormData();
    formData.append('file', { uri: file.uri, name: file.name, type: 'text/csv' } as unknown as Blob);
    formData.append('admin_email', await currentAdminEmail());
    const response = await fetch(`${API_BASE_URL}/datasets/upload/`, {
      method: 'POST',
      headers: await authHeader(),
      body: formData,
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to upload dataset: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof AuthError) throw err;
    console.log('[mock] uploading dataset:', file);
    return mockNetworkDelay({ success: true });
  }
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
    if (err instanceof AuthError) throw err;
    console.log('[mock] saving crop care instructions:', input);
    return mockNetworkDelay({ success: true });
  }
}
