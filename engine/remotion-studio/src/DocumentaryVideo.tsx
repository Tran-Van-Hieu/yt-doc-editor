import React from "react";
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame } from "remotion";
import { BeatTimelineItem, DocumentaryProps, THEME, ThemeProvider } from "./theme";
import { useEditorialFonts } from "./fonts";
import { EASE_EDITORIAL } from "./components/MotionPrimitives";
import { MoodyStockScene } from "./scenes/MoodyStockScene";
import { KineticQuoteScene } from "./scenes/KineticQuoteScene";
import { DataChartScene } from "./scenes/DataChartScene";
import { ResearchDocumentCard } from "./scenes/ResearchDocumentCard";
import { LineChartScene } from "./scenes/LineChartScene";
import { PsychDiagramScene } from "./scenes/PsychDiagramScene";
import { ChapterCardScene } from "./scenes/ChapterCardScene";
import { DocumentaryLocationScene } from "./scenes/DocumentaryLocationScene";
import { ArchivalPhotoScene } from "./scenes/ArchivalPhotoScene";
import { DocumentaryClippingScene } from "./scenes/DocumentaryClippingScene";
import { DocumentaryTimelineScene } from "./scenes/DocumentaryTimelineScene";
import { DocumentarySplitScene } from "./scenes/DocumentarySplitScene";
import { DocumentaryTitleCard } from "./scenes/DocumentaryTitleCard";
import { NaturalStockScene } from "./scenes/NaturalStockScene";
import { ChronosStatOverlay } from "./scenes/ChronosStatOverlay";
import { SatelliteMapScene } from "./scenes/SatelliteMapScene";
import { DepthCrossSectionScene } from "./scenes/DepthCrossSectionScene";
import { SonarScanScene } from "./scenes/SonarScanScene";
import { LightSpectrumScene } from "./scenes/LightSpectrumScene";

const BeatWrapper: React.FC<{ beat: BeatTimelineItem; isFirst: boolean }> = ({ beat, isFirst }) => {
  const frame = useCurrentFrame();
  const fadeIn = isFirst
    ? interpolate(frame, [0, 8], [0, 1], { extrapolateRight: "clamp", easing: EASE_EDITORIAL })
    : 1;

  const renderScene = () => {
    const p = beat.props || {};
    switch (beat.scene) {
      case "MoodyStockScene":
        return (
          <MoodyStockScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            cornerTag={p.cornerTag}
            zoomDirection={p.zoomDirection}
          />
        );
      case "KineticQuoteScene":
        return (
          <KineticQuoteScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            headline={p.headline || ""}
            sublabel={p.sublabel}
          />
        );
      case "DataChartScene":
        return (
          <DataChartScene
            variant={p.variant || "comparison_bars"}
            title={p.title || ""}
            source={p.source}
            subtitle={p.subtitle}
            bigNumber={p.bigNumber}
            data={p.data}
            durationFrames={beat.duration_frames}
          />
        );
      case "ResearchDocumentCard":
        return (
          <ResearchDocumentCard
            caseId={p.caseId || "CASE FILE"}
            author={p.author || ""}
            docTitle={p.docTitle || ""}
            excerpt={p.excerpt || ""}
            highlightPhrase={p.highlightPhrase || ""}
            durationFrames={beat.duration_frames}
          />
        );
      case "LineChartScene":
        return (
          <LineChartScene
            title={p.title || ""}
            headline={p.headline}
            subtitle={p.subtitle}
            annotation={p.annotation}
            unit={p.unit}
            points={p.points || []}
            badge={p.badge}
            source={p.source}
            durationFrames={beat.duration_frames}
          />
        );
      case "PsychDiagramScene":
        return (
          <PsychDiagramScene
            title={p.title || ""}
            centerLabel={p.centerLabel || "WORKING MEMORY"}
            remainingPct={p.remainingPct ?? 12}
            nodes={p.nodes || []}
            durationFrames={beat.duration_frames}
          />
        );
      case "ChapterCardScene":
        return (
          <ChapterCardScene
            partLabel={p.partLabel || "PART 01"}
            chapterTitle={p.chapterTitle || ""}
            subtitle={p.subtitle}
            durationFrames={beat.duration_frames}
          />
        );
      case "DocumentaryLocationScene":
        return (
          <DocumentaryLocationScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            location={p.location || ""}
            dateLabel={p.dateLabel}
          />
        );
      case "ArchivalPhotoScene":
        return (
          <ArchivalPhotoScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            caption={p.caption}
            zoomDirection={p.zoomDirection}
          />
        );
      case "DocumentaryClippingScene":
        return (
          <DocumentaryClippingScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            publication={p.publication || ""}
            author={p.author || ""}
            docTitle={p.docTitle || ""}
            excerpt={p.excerpt || ""}
            highlightPhrase={p.highlightPhrase || ""}
            durationFrames={beat.duration_frames}
          />
        );
      case "DocumentaryTimelineScene":
        return (
          <DocumentaryTimelineScene
            title={p.title || ""}
            subtitle={p.subtitle}
            milestones={p.milestones || []}
            source={p.source}
            durationFrames={beat.duration_frames}
          />
        );
      case "DocumentarySplitScene":
        return (
          <DocumentarySplitScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            secondaryMediaFile={beat.secondaryMediaFile}
            secondaryMediaType={beat.secondaryMediaType}
            leftLabel={p.leftLabel}
            rightLabel={p.rightLabel}
            durationFrames={beat.duration_frames}
          />
        );
      case "DocumentaryTitleCard":
        return (
          <DocumentaryTitleCard
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            partLabel={p.partLabel || "CHAPTER I"}
            chapterTitle={p.chapterTitle || ""}
            subtitle={p.subtitle}
          />
        );
      case "NaturalStockScene":
        return (
          <NaturalStockScene
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            sourceLabel={p.sourceLabel}
            bottomLabel={p.bottomLabel}
            zoomDirection={p.zoomDirection}
          />
        );
      case "ChronosStatOverlay":
        return (
          <ChronosStatOverlay
            mediaFile={beat.mediaFile}
            mediaType={beat.mediaType}
            durationFrames={beat.duration_frames}
            topText={p.topText || ""}
            bigNumber={p.bigNumber || ""}
            unit={p.unit}
          />
        );
      case "SatelliteMapScene":
        return (
          <SatelliteMapScene
            mediaFile={beat.mediaFile}
            durationFrames={beat.duration_frames}
            zoomMode={p.zoomMode}
            showLine={p.showLine}
            showCurrentArrow={p.showCurrentArrow}
            sourceLabel={p.sourceLabel}
          />
        );
      case "DepthCrossSectionScene":
        return (
          <DepthCrossSectionScene
            durationFrames={beat.duration_frames}
            sourceLabel={p.sourceLabel}
            trenchName={p.trenchName}
            trenchDepthMeters={p.trenchDepthMeters}
            compareName={p.compareName}
            compareHeightMeters={p.compareHeightMeters}
          />
        );
      case "SonarScanScene":
        return (
          <SonarScanScene
            mediaFile={beat.mediaFile}
            durationFrames={beat.duration_frames}
            sourceLabel={p.sourceLabel}
          />
        );
      case "LightSpectrumScene":
        return (
          <LightSpectrumScene
            durationFrames={beat.duration_frames}
            sourceLabel={p.sourceLabel}
          />
        );
      default:
        return <AbsoluteFill style={{ backgroundColor: THEME.bg }} />;
    }
  };

  return <AbsoluteFill style={{ opacity: fadeIn }}>{renderScene()}</AbsoluteFill>;
};

export const DocumentaryVideo: React.FC<DocumentaryProps> = ({ beats, genre = "science_nature" }) => {
  useEditorialFonts();
  return (
    <ThemeProvider genre={genre}>
      <AbsoluteFill style={{ backgroundColor: THEME.bgDeep }}>
        {beats.map((beat, idx) => (
          <Sequence
            key={beat.id}
            from={beat.start_frame}
            durationInFrames={beat.duration_frames}
            name={`Beat_${beat.id}_${beat.scene}`}
          >
            <BeatWrapper beat={beat} isFirst={idx === 0} />
          </Sequence>
        ))}
      </AbsoluteFill>
    </ThemeProvider>
  );
};
