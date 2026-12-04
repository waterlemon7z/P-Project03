import { View, Image, StyleProp, ViewStyle } from "react-native";
import { ReactNode } from "react";

// 피그마 유리 효과(흰색 채우기 + 빛 반사 테두리 + 바깥 그림자)를 그대로 그린 이미지
// 그림자가 들어갈 여백 16pt가 이미지 사방에 붙어 있어요.
const PAD = 16;
const GLASS = {
  back: { w: 50, h: 50, src: require("../../assets/images/glass_back.png") },
  pill: { w: 204, h: 41, src: require("../../assets/images/glass_pill.png") },
  bar: { w: 342, h: 82, src: require("../../assets/images/glass_bar.png") },
  tab: { w: 79, h: 64, src: require("../../assets/images/glass_tab.png") },
};

type Props = {
  kind: keyof typeof GLASS;
  style?: StyleProp<ViewStyle>;
  children?: ReactNode;
};

export default function Glass({ kind, style, children }: Props) {
  const { w, h, src } = GLASS[kind];
  return (
    <View style={[{ width: w, height: h, alignItems: "center", justifyContent: "center" }, style]}>
      <Image
        source={src}
        style={{ position: "absolute", left: -PAD, top: -PAD, width: w + PAD * 2, height: h + PAD * 2 }}
      />
      {children}
    </View>
  );
}
