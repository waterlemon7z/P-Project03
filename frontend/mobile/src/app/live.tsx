import { useEffect, useRef, useState } from "react";
import { View, Text, Pressable, StyleSheet, Animated, Alert } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { router } from "expo-router";
import { useAudioRecorder, AudioModule, RecordingPresets, setAudioModeAsync } from "expo-audio";
import MicButton from "../components/MicButton";
import BottomNav from "../components/BottomNav";
import Glass from "../components/Glass";
import { BackIcon } from "../components/Icons";
import { COLORS } from "../theme";

function formatTime(sec: number) {
  return `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;
}

export default function Live() {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [isRecording, setIsRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const pulse = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    if (!isRecording) return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [isRecording]);

  useEffect(() => {
    if (!isRecording) {
      pulse.setValue(1);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1.06, duration: 1000, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 1, duration: 1000, useNativeDriver: true }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [isRecording]);

  const toggleRecording = async () => {
    if (isRecording) {
      await recorder.stop();
      setIsRecording(false);
      return;
    }
    const { granted } = await AudioModule.requestRecordingPermissionsAsync();
    if (!granted) {
      Alert.alert("마이크 권한이 필요해요", "설정에서 마이크 권한을 허용해 주세요.");
      return;
    }
    await setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true });
    await recorder.prepareToRecordAsync();
    recorder.record();
    setSeconds(0);
    setIsRecording(true);
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.top}>
        <Pressable onPress={() => router.back()}>
          <Glass kind="back">
            <BackIcon />
          </Glass>
        </Pressable>
        <Glass kind="pill">
          <Text style={styles.pillText}>
            {isRecording ? `Listening...  ${formatTime(seconds)}` : "Listening..."}
          </Text>
        </Glass>
      </View>

      <View style={styles.center}>
        <MicButton pulse={pulse} onPress={toggleRecording} />
      </View>

      <View style={styles.texts}>
        <Text style={styles.title}>
          {isRecording ? "통화 녹음 중입니다." : "마이크를 눌러 시작하세요"}
        </Text>
        <Text style={styles.subtitle}>스피커폰을 켜고 휴대폰을 가까이 대주세요.</Text>
      </View>

      <View style={styles.bottom}>
        <BottomNav active="call" />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: COLORS.bg },
  top: { flexDirection: "row", alignItems: "center", gap: 19, paddingLeft: 33, marginTop: 20 },
  // 피그마 Listening: 검정 + #F56969 20% → #311515, 그림자 Y4 Blur4 25%
  pillText: {
    fontSize: 15,
    color: "#311515",
    textShadowColor: "rgba(0,0,0,0.25)",
    textShadowOffset: { width: 0, height: 4 },
    textShadowRadius: 4,
  },
  center: { flex: 1, alignItems: "center", justifyContent: "center", paddingTop: 30 },
  texts: { alignItems: "center", gap: 14, paddingBottom: 64 },
  title: { fontSize: 20, fontWeight: "600", color: COLORS.text },
  subtitle: { fontSize: 14, color: "#A8A8A8" },
  bottom: { paddingBottom: 22 },
});
