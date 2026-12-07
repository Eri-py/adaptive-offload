import { useCallback, useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';
import { useCameraPermissions } from 'expo-camera';
import type { CameraView, PermissionResponse } from 'expo-camera';
import { pickFromLibrary } from '../services/pickPhoto';
import type { ChosenPhoto, PhotoOutcome } from '../services/pickPhoto';

export type UsePhotoCapture = {
  cameraRef: RefObject<CameraView | null>;
  // Null until the system has answered.
  permission: PermissionResponse | null;
  requestPermission: () => Promise<PermissionResponse>;
  // Takes a still from the viewfinder; null when the camera could not (the reason is in `notice`).
  takePhoto: () => Promise<ChosenPhoto | null>;
  // Opens the system picker; null when cancelled or failed.
  pickLibraryPhoto: () => Promise<ChosenPhoto | null>;
  // Why the last capture or library pick failed, or null.
  notice: string | null;
};

function libraryNoticeFor(outcome: PhotoOutcome): string | null {
  switch (outcome.kind) {
    case 'cancelled':
    case 'picked':
      return null;
    case 'denied':
      return outcome.canAskAgain
        ? 'Photo access was denied. Try again to grant it.'
        : 'Photo access is off. Enable it in Settings; samples still work.';
    case 'error':
      return `Could not load the photo: ${outcome.message}`;
  }
}

// The camera permission is asked for the first time the viewfinder is used; a denial leaves
// samples and the library working.
export function usePhotoCapture(): UsePhotoCapture {
  const cameraRef = useRef<CameraView>(null);
  const [permission, requestPermission] = useCameraPermissions();
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (permission !== null && permission.status === 'undetermined' && permission.canAskAgain) {
      void requestPermission();
    }
  }, [permission, requestPermission]);

  const takePhoto = useCallback(async (): Promise<ChosenPhoto | null> => {
    try {
      const picture = await cameraRef.current?.takePictureAsync({ quality: 0.9 });
      if (picture === undefined) {
        setNotice('The camera is not ready yet.');
        return null;
      }
      setNotice(null);
      return { uri: picture.uri, source: 'camera', sample: null };
    } catch (error) {
      setNotice(
        `Could not take the photo: ${error instanceof Error ? error.message : String(error)}`,
      );
      return null;
    }
  }, []);

  const pickLibraryPhoto = useCallback(async (): Promise<ChosenPhoto | null> => {
    const outcome = await pickFromLibrary();
    setNotice(libraryNoticeFor(outcome));
    return outcome.kind === 'picked' ? outcome.photo : null;
  }, []);

  return { cameraRef, permission, requestPermission, takePhoto, pickLibraryPhoto, notice };
}
