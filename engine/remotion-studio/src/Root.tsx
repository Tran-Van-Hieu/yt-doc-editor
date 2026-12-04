import React from "react";
import { Composition } from "remotion";
import { DocumentaryVideo } from "./DocumentaryVideo";
import { DocumentaryProps } from "./theme";
import defaultProps from "./props.json";

export const RemotionRoot: React.FC = () => {
  const props = defaultProps as DocumentaryProps;
  return (
    <Composition
      id="DocumentaryVideo"
      component={DocumentaryVideo}
      durationInFrames={Math.max(30, props.totalFrames || 2700)}
      fps={props.fps || 30}
      width={props.width || 1920}
      height={props.height || 1080}
      defaultProps={props}
    />
  );
};
