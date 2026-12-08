import { Alert } from "react-native";
import { router } from "expo-router";
import TextAnalyzeForm from "../components/TextAnalyzeForm";
import { requestAnalysis } from "../api/client";

export default function Url() {
  const onSubmit = async (url: string) => {
    try {
      const id = await requestAnalysis("url", url);
      router.push({ pathname: "/result/[id]", params: { id } });
    } catch (e: unknown) {
      Alert.alert("요청 실패", e instanceof Error ? e.message : "분석 요청에 실패했어요.");
    }
  };

  return (
    <TextAnalyzeForm
      label="의심되는 링크를 붙여넣어 주세요"
      placeholder="예) https://example.com"
      keyboardType="url"
      onSubmit={onSubmit}
    />
  );
}
