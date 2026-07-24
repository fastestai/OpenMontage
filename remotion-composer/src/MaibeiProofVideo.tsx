import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type Segment = {
  id: string;
  start: number;
  end: number;
  caption: string;
  hot: string[];
};

export type ProductProofBrand = {
  name: string;
  logo: string;
  colors?: {
    primary?: string;
    accent?: string;
    ink?: string;
  };
};

type ProductProofCopy = {
  hookKicker: string;
  hookHeadline: string[];
  beforeLabel: string;
  afterLabel: string;
  painHeadline: string[];
  painTags: string[];
  closeupHeadline: string;
  closeupPill: string;
  ctaHeadline: string[];
  ctaSupportText: string;
};

type LayoutVariant =
  | "result_wall"
  | "scene_compare"
  | "tryon_fit"
  | "motion_video"
  | "ad_video_timeline";

export type ProductProofVideoProps = {
  assetBase: string;
  brand?: ProductProofBrand;
  title: string;
  cta: string;
  durationSeconds: number;
  segments: Segment[];
  media?: Partial<MediaSet>;
  copy?: Partial<ProductProofCopy>;
  resultPanelTitle?: string;
  operationPill?: string;
  capabilityTitle?: string;
  capabilityCards?: CapabilityCard[];
  layoutVariant?: LayoutVariant;
};

export type MaibeiProofVideoProps = ProductProofVideoProps;

type MediaSet = {
  input1: string;
  input2: string;
  output1: string;
  output2: string;
  output3: string;
  output4: string;
  recording: string;
  supportImage1: string;
  supportImage2: string;
  supportVideo: string;
};

type CapabilityCard = {
  label: string;
  media: keyof MediaSet;
  type: "image" | "video";
};

const DEFAULT_SEGMENTS: Segment[] = [
  {
    id: "s01",
    start: 0,
    end: 5.2,
    caption: "AI 重构六一八了，商家别再卡在拍摄排期里。",
    hot: ["六一八"],
  },
  {
    id: "s02",
    start: 5.2,
    end: 11.6,
    caption: "拖慢上新的，是原图不能快速变主图、详情图、场景图和短视频。",
    hot: ["拖慢上新", "主图", "短视频"],
  },
  {
    id: "s03",
    start: 11.6,
    end: 20.2,
    caption: "商品套图页先看操作：上传商品图，确认比例画质，再填写套图要求。",
    hot: ["商品套图页", "套图要求"],
  },
  {
    id: "s04",
    start: 20.2,
    end: 28.8,
    caption: "放大看：主体、穿搭关系、材质卖点都留住，才敢上架和投流。",
    hot: ["放大看", "上架", "投流"],
  },
  {
    id: "s05",
    start: 28.8,
    end: 38.6,
    caption: "再看三个功能：换场景做多渠道画面，AI 模特做上身效果，一键生视频做动态素材。",
    hot: ["换场景", "AI 模特", "一键生视频"],
  },
  {
    id: "s06",
    start: 38.6,
    end: 48,
    caption: "所以别只看热闹。六一八后要降本，先补商品图产能。点主页链接，上传一张图试试。",
    hot: ["商品图产能", "上传一张图"],
  },
];

const DEFAULT_MEDIA: MediaSet = {
  input1: "set-input-1.jpg",
  input2: "set-input-2.png",
  output1: "set-output-1.jpg",
  output2: "set-output-2.jpg",
  output3: "set-output-3.jpg",
  output4: "set-input-1.jpg",
  recording: "set-recording-normalized.mp4",
  supportImage1: "scene-output.jpg",
  supportImage2: "tryon-output.jpg",
  supportVideo: "bb-video-output-normalized.mp4",
};

const DEFAULT_CAPABILITY_CARDS: CapabilityCard[] = [
  { label: "换场景", media: "supportImage1", type: "image" },
  { label: "AI 模特", media: "supportImage2", type: "image" },
  { label: "一键生视频", media: "supportVideo", type: "video" },
];

const DEFAULT_BRAND: ProductProofBrand = {
  name: "卖倍AI",
  logo: "maibei-logo.png",
  colors: {
    primary: "#2563eb",
    accent: "#ff8a00",
    ink: "#111827",
  },
};

const DEFAULT_COPY: ProductProofCopy = {
  hookKicker: "商品图产能，不是热点热闹",
  hookHeadline: ["一张商品图", "直接变成一套上新素材"],
  beforeLabel: "生成前",
  afterLabel: "生成后",
  painHeadline: ["拖慢上新的", "不是不会追热点"],
  painTags: ["设计排队", "投流缺素材", "改图太慢"],
  closeupHeadline: "放大看，能不能真的上架",
  closeupPill: "局部检查",
  ctaHeadline: ["别只看热闹", "先补商品图产能"],
  ctaSupportText: "原图进来，主图、卖点图、场景图一起出来",
};

const BLUE = "#2563eb";
const ORANGE = "#ff8a00";
const INK = "#111827";
const CAPTION_BG = "rgba(17, 24, 39, 0.84)";

const secToFrame = (sec: number, fps: number) => Math.round(sec * fps);

const asset = (base: string, name: string) => {
  if (/^(https?:|file:|\/)/.test(name)) {
    return name;
  }
  return staticFile(`${base}/${name}`);
};

const inOut = (
  frame: number,
  start: number,
  end: number,
  fps: number,
  inSec = 0.35,
  outSec = 0.25,
) => {
  const inFrames = inSec * fps;
  const outFrames = outSec * fps;
  const fadeIn = interpolate(frame, [start, start + inFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const fadeOut = interpolate(frame, [end - outFrames, end], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.7, 0, 0.84, 0),
  });
  return Math.min(fadeIn, fadeOut);
};

const rise = (localFrame: number, fps: number, distance = 42) =>
  interpolate(localFrame, [0, 0.5 * fps], [distance, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

const Brand = ({ base, brand }: { base: string; brand: ProductProofBrand }) => (
  <div
    style={{
      position: "absolute",
      top: 42,
      left: 44,
      zIndex: 80,
      display: "flex",
      alignItems: "center",
      gap: 14,
      padding: "13px 18px",
      borderRadius: 999,
      background: "rgba(255,255,255,.9)",
      border: `2px solid ${brand.colors?.primary ?? BLUE}29`,
      boxShadow: "0 14px 38px rgba(37,99,235,.12)",
    }}
  >
    <Img src={asset(base, brand.logo)} style={{ height: 38, width: "auto" }} />
    <span style={{ fontWeight: 900, fontSize: 24, color: brand.colors?.ink ?? INK }}>{brand.name}</span>
  </div>
);

const Background = () => (
  <AbsoluteFill
    style={{
      background:
        "radial-gradient(circle at 78% 12%, rgba(37,99,235,.18), transparent 32%), linear-gradient(180deg,#f8fbff 0%,#eef5ff 100%)",
      overflow: "hidden",
    }}
  >
    <div
      style={{
        position: "absolute",
        inset: 0,
        backgroundImage:
          "linear-gradient(rgba(37,99,235,.08) 1px, transparent 1px), linear-gradient(90deg, rgba(37,99,235,.08) 1px, transparent 1px)",
        backgroundSize: "54px 54px",
        opacity: 0.55,
      }}
    />
  </AbsoluteFill>
);

const MediaCard = ({
  children,
  style,
}: {
  children: React.ReactNode;
  style: React.CSSProperties;
}) => (
  <div
    style={{
      position: "absolute",
      overflow: "hidden",
      borderRadius: 32,
      border: "3px solid #d8e3f8",
      background: "white",
      boxShadow: "0 24px 60px rgba(37,99,235,.16)",
      ...style,
    }}
  >
    {children}
  </div>
);

const FitImg = ({ base, name }: { base: string; name: string }) => (
  <Img
    src={asset(base, name)}
    style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
  />
);

const isVideoName = (name: string) => /\.(mp4|mov|webm)$/i.test(name);

const ProofMedia = ({
  base,
  name,
  preferVideo = false,
  fit = "cover",
}: {
  base: string;
  name: string;
  preferVideo?: boolean;
  fit?: React.CSSProperties["objectFit"];
}) =>
  isVideoName(name) ? (
    <OffthreadVideo
      src={asset(base, name)}
      muted
      style={{ width: "100%", height: "100%", objectFit: fit, display: "block", background: "white" }}
    />
  ) : (
    <Img
      src={asset(base, name)}
      style={{ width: "100%", height: "100%", objectFit: fit, display: "block" }}
    />
  );

const Pill = ({
  children,
  orange = false,
  style,
}: {
  children: React.ReactNode;
  orange?: boolean;
  style?: React.CSSProperties;
}) => (
  <div
    style={{
      position: "absolute",
      zIndex: 50,
      display: "inline-flex",
      alignItems: "center",
      padding: "10px 16px",
      borderRadius: 999,
      color: orange ? INK : "white",
      background: orange ? ORANGE : BLUE,
      fontWeight: 950,
      fontSize: 24,
      ...style,
    }}
  >
    {children}
  </div>
);

const TutorialStep = ({
  index,
  title,
  note,
  top,
}: {
  index: number;
  title: string;
  note: string;
  top: number;
}) => (
  <div
    style={{
      position: "absolute",
      left: 54,
      top,
      width: 286,
      padding: "18px 18px 18px 22px",
      borderRadius: 24,
      background: "rgba(255,255,255,.94)",
      border: "3px solid rgba(37,99,235,.18)",
      boxShadow: "0 18px 44px rgba(37,99,235,.13)",
      zIndex: 50,
    }}
  >
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 12,
        marginBottom: 8,
      }}
    >
      <div
        style={{
          width: 42,
          height: 42,
          borderRadius: 999,
          background: ORANGE,
          color: INK,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontSize: 25,
          fontWeight: 950,
        }}
      >
        {index}
      </div>
      <div style={{ color: INK, fontSize: 28, fontWeight: 950 }}>{title}</div>
    </div>
    <div style={{ color: "#4b5563", fontSize: 22, lineHeight: 1.25, fontWeight: 800 }}>
      {note}
    </div>
  </div>
);

const FullRecording = ({
  base,
  name,
  startFrom,
  focus = "center",
}: {
  base: string;
  name: string;
  startFrom: number;
  focus?: "left" | "center";
}) => (
  <div
    style={{
      position: "absolute",
      left: 54,
      top: 202,
      width: 972,
      height: 850,
      borderRadius: 36,
      overflow: "hidden",
      border: "4px solid rgba(37,99,235,.22)",
      background: "white",
      boxShadow: "0 26px 70px rgba(37,99,235,.2)",
      zIndex: 30,
    }}
  >
    <OffthreadVideo
      src={asset(base, name)}
      startFrom={startFrom}
      muted
      style={{
        width: "100%",
        height: "100%",
        objectFit: "contain",
        objectPosition: focus === "left" ? "42% top" : "center top",
        transform: focus === "left" ? "scale(1.16)" : undefined,
        transformOrigin: focus === "left" ? "42% 12%" : undefined,
        background: "white",
      }}
    />
  </div>
);

const Caption = ({ segment }: { segment: Segment }) => {
  const parts = segment.hot.reduce<React.ReactNode[]>((acc, hot) => {
    const next: React.ReactNode[] = [];
    for (const item of acc.length ? acc : [segment.caption]) {
      if (typeof item !== "string") {
        next.push(item);
        continue;
      }
      const split = item.split(hot);
      split.forEach((chunk, index) => {
        if (chunk) next.push(chunk);
        if (index < split.length - 1) {
          next.push(
            <span key={`${hot}-${index}`} style={{ color: ORANGE, fontSize: 60 }}>
              {hot}
            </span>,
          );
        }
      });
    }
    return next;
  }, []);

  return (
    <div
      style={{
        position: "absolute",
        left: 54,
        right: 54,
        bottom: segment.id === "s06" ? 68 : 82,
        zIndex: 90,
        padding: "18px 22px",
        borderRadius: 26,
        background: CAPTION_BG,
        boxShadow: "0 18px 44px rgba(17,24,39,.2)",
        color: "white",
        fontSize: 48,
        lineHeight: 1.22,
        fontWeight: 950,
        textShadow: "0 3px 0 #111827, 0 0 18px rgba(17,24,39,.42)",
      }}
    >
      {parts}
    </div>
  );
};

const Scene = ({
  start,
  end,
  children,
}: {
  start: number;
  end: number;
  children: (localFrame: number) => React.ReactNode;
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const startFrame = secToFrame(start, fps);
  const endFrame = secToFrame(end, fps);
  const opacity = inOut(frame, startFrame, endFrame, fps);
  const localFrame = frame - startFrame;
  return (
    <Sequence
      from={startFrame}
      durationInFrames={endFrame - startFrame}
      layout="none"
    >
      <AbsoluteFill style={{ opacity }}>{children(localFrame)}</AbsoluteFill>
    </Sequence>
  );
};

const ResultPanel = ({
  base,
  media,
  title,
}: {
  base: string;
  media: MediaSet;
  title: string;
}) => (
  <div
    style={{
      position: "absolute",
      right: 88,
      top: 370,
      width: 455,
      height: 610,
      zIndex: 40,
      display: "grid",
      gridTemplateColumns: "1fr 1fr",
      gridTemplateRows: "auto 1fr 1fr",
      gap: 14,
      padding: 18,
      borderRadius: 30,
      background: "rgba(255,255,255,.94)",
      border: "3px solid rgba(37,99,235,.18)",
      boxShadow: "0 20px 54px rgba(37,99,235,.18)",
    }}
  >
    <div
      style={{
        gridColumn: "1 / -1",
        fontSize: 28,
        fontWeight: 950,
        color: BLUE,
      }}
    >
      {title}
    </div>
    {[media.output1, media.output2, media.output3, media.output4].map(
      (name) => (
        <div key={name} style={{ overflow: "hidden", borderRadius: 20, border: "2px solid #d8e3f8" }}>
          <FitImg base={base} name={name} />
        </div>
      ),
    )}
  </div>
);

export const ProductProofVertical: React.FC<ProductProofVideoProps> = ({
  assetBase,
  brand: brandOverrides,
  title,
  cta,
  durationSeconds,
  segments = DEFAULT_SEGMENTS,
  media: mediaOverrides,
  copy: copyOverrides,
  resultPanelTitle = "同一商品生成结果",
  operationPill = "商品套图真实操作链路",
  capabilityTitle = "不止套图，再补三种素材能力",
  capabilityCards = DEFAULT_CAPABILITY_CARDS,
  layoutVariant = "result_wall",
}) => {
  const media = { ...DEFAULT_MEDIA, ...mediaOverrides };
  const brand = {
    ...DEFAULT_BRAND,
    ...brandOverrides,
    colors: { ...DEFAULT_BRAND.colors, ...brandOverrides?.colors },
  };
  const copy = { ...DEFAULT_COPY, ...copyOverrides };
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const activeSegment =
    segments.find((s) => frame >= secToFrame(s.start, fps) && frame < secToFrame(s.end, fps)) ||
    segments[segments.length - 1];
  const slowPush = interpolate(frame, [0, durationSeconds * fps], [1, 1.018], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill style={{ fontFamily: '-apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", Arial, sans-serif' }}>
      <Background />
      <Brand base={assetBase} brand={brand} />

      <Scene start={0} end={5.2}>
        {(localFrame) => (
          <>
            <div
              style={{
                position: "absolute",
                top: 136 + rise(localFrame, fps, 26),
                left: 54,
                fontSize: 28,
                fontWeight: 950,
                color: BLUE,
              }}
            >
              {copy.hookKicker}
            </div>
            <div
              style={{
                position: "absolute",
                top: 176 + rise(localFrame, fps, 42),
                left: 54,
                right: 54,
                fontSize: 72,
                lineHeight: 1.04,
                fontWeight: 950,
                color: INK,
              }}
            >
              {copy.hookHeadline.map((line) => (
                <div key={line}>{line}</div>
              ))}
            </div>
            {layoutVariant === "scene_compare" ? (
              <>
                <MediaCard style={{ left: 54, top: 392, width: 424, height: 680 }}>
                  <FitImg base={assetBase} name={media.input1} />
                </MediaCard>
                <MediaCard style={{ right: 54, top: 332, width: 520, height: 740 }}>
                  <FitImg base={assetBase} name={media.output1} />
                </MediaCard>
                <MediaCard style={{ left: 500, top: 1110, width: 240, height: 292 }}>
                  <FitImg base={assetBase} name={media.output2} />
                </MediaCard>
              </>
            ) : layoutVariant === "tryon_fit" ? (
              <>
                <MediaCard style={{ left: 54, top: 392, width: 380, height: 690 }}>
                  <FitImg base={assetBase} name={media.input1} />
                </MediaCard>
                <MediaCard style={{ right: 54, top: 330, width: 500, height: 760 }}>
                  <FitImg base={assetBase} name={media.output1} />
                </MediaCard>
                <MediaCard style={{ left: 90, top: 1118, width: 330, height: 238 }}>
                  <FitImg base={assetBase} name={media.input2} />
                </MediaCard>
              </>
            ) : layoutVariant === "motion_video" || layoutVariant === "ad_video_timeline" ? (
              <>
                <MediaCard style={{ left: 54, top: 392, width: 352, height: 520 }}>
                  <FitImg base={assetBase} name={media.input1} />
                </MediaCard>
                <MediaCard style={{ right: 54, top: 330, width: 558, height: 720 }}>
                  <ProofMedia base={assetBase} name={media.supportVideo} preferVideo fit="cover" />
                </MediaCard>
                <MediaCard style={{ left: 92, top: 954, width: 284, height: 330 }}>
                  <FitImg base={assetBase} name={media.output1} />
                </MediaCard>
              </>
            ) : (
              <>
                <MediaCard style={{ left: 54, top: 392, width: 372, height: 520 }}>
                  <FitImg base={assetBase} name={media.input1} />
                </MediaCard>
                <MediaCard style={{ left: 90, top: 840, width: 292, height: 404 }}>
                  <FitImg base={assetBase} name={media.input2} />
                </MediaCard>
                <MediaCard style={{ right: 54, top: 350, width: 458, height: 480 }}>
                  <FitImg base={assetBase} name={media.output1} />
                </MediaCard>
                <MediaCard style={{ right: 54, top: 842, width: 218, height: 318 }}>
                  <FitImg base={assetBase} name={media.output2} />
                </MediaCard>
                <MediaCard style={{ right: 294, top: 842, width: 218, height: 318 }}>
                  <FitImg base={assetBase} name={media.output3} />
                </MediaCard>
              </>
            )}
            <Pill orange style={{ left: 70, top: 350 }}>{copy.beforeLabel}</Pill>
            <Pill style={{ right: 76, top: 308 }}>{copy.afterLabel}</Pill>
          </>
        )}
      </Scene>

      <Scene start={5.2} end={11.6}>
        {() => (
          <>
            <div style={{ position: "absolute", top: 178, left: 54, fontSize: 64, lineHeight: 1.08, fontWeight: 950 }}>
              {copy.painHeadline.map((line) => (
                <div key={line}>{line}</div>
              ))}
            </div>
            <div
              style={{
                position: "absolute",
                left: 64,
                top: 392,
                width: 952,
                height: 960,
                borderRadius: 38,
                overflow: "hidden",
                border: "3px solid rgba(37,99,235,.18)",
                transform: `scale(${slowPush})`,
                transformOrigin: "center",
                display: "grid",
                gridTemplateColumns: layoutVariant === "ad_video_timeline" ? "1fr 1fr 1fr" : "1.2fr 1fr",
                gap: 18,
                padding: 22,
                background: "rgba(255,255,255,.86)",
              }}
            >
              {[media.input1, media.output1, layoutVariant === "ad_video_timeline" ? media.supportImage1 : media.output2].map((name, index) => (
                <div
                  key={`${name}-${index}`}
                  style={{
                    position: "relative",
                    overflow: "hidden",
                    borderRadius: 28,
                    background: "white",
                    border: "3px solid #d8e3f8",
                    boxShadow: "0 18px 42px rgba(37,99,235,.12)",
                    gridRow: index === 1 && layoutVariant !== "ad_video_timeline" ? "1 / 3" : undefined,
                  }}
                >
                  <ProofMedia base={assetBase} name={name} />
                </div>
              ))}
            </div>
            {copy.painTags.map((label, index) => (
              <div
                key={label}
                style={{
                  position: "absolute",
                  left: 70 + index * 170,
                  top: 1398,
                  padding: "11px 18px",
                  borderRadius: 999,
                  background: "white",
                  color: INK,
                  border: `3px solid ${BLUE}`,
                  fontSize: 25,
                  fontWeight: 950,
                }}
              >
                {label}
              </div>
            ))}
          </>
        )}
      </Scene>

      <Scene start={11.6} end={20.2}>
        {() => (
          <>
            <Pill style={{ left: 54, top: 160 }}>{operationPill}</Pill>
            <FullRecording
              base={assetBase}
              name={media.recording}
              startFrom={secToFrame(1.0, fps)}
              focus="left"
            />
          </>
        )}
      </Scene>

      <Scene start={20.2} end={28.8}>
        {(localFrame) => {
          const zoom = interpolate(localFrame, [0, 8.6 * fps], [1, 1.07], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          });
          return (
            <>
              <div style={{ position: "absolute", top: 156, left: 54, fontSize: 60, fontWeight: 950 }}>
                {copy.closeupHeadline}
              </div>
              <MediaCard style={{ left: 66, top: 286, width: 948, height: 760 }}>
                <div style={{ width: "100%", height: "100%", transform: `scale(${zoom})` }}>
                  <FitImg base={assetBase} name={media.output1} />
                </div>
              </MediaCard>
              <MediaCard style={{ left: 66, top: 1088, width: 456, height: 386 }}>
                <FitImg base={assetBase} name={media.output2} />
              </MediaCard>
              <MediaCard style={{ right: 66, top: 1088, width: 456, height: 386 }}>
                <FitImg base={assetBase} name={media.output3} />
              </MediaCard>
              <Pill orange style={{ left: 86, top: 1050 }}>{copy.closeupPill}</Pill>
            </>
          );
        }}
      </Scene>

      <Scene start={28.8} end={38.6}>
        {(localFrame) => {
          const y = interpolate(localFrame, [0, 6 * fps], [0, -18], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.45, 0, 0.55, 1),
          });
          return (
            <>
              <div style={{ position: "absolute", top: 150, left: 54, right: 54, fontSize: 58, fontWeight: 950 }}>
                {capabilityTitle}
              </div>
              {layoutVariant === "motion_video" || layoutVariant === "ad_video_timeline" ? (
                <>
                  <MediaCard style={{ left: 54, top: 320 + y, width: 620, height: 860 }}>
                    <ProofMedia base={assetBase} name={media.supportVideo} preferVideo fit="cover" />
                    <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: "18px 18px", color: "white", background: INK, fontSize: 30, fontWeight: 950 }}>
                      真实生成视频结果
                    </div>
                  </MediaCard>
                  {[media.supportImage1, media.supportImage2].map((name, index) => (
                    <MediaCard key={name} style={{ right: 54, top: 320 + index * 432 + y, width: 330, height: 400 }}>
                      <FitImg base={assetBase} name={name} />
                    </MediaCard>
                  ))}
                </>
              ) : capabilityCards.slice(0, 3).map((card, index) => {
                const left = index === 0 ? 54 : index === 1 ? 386 : undefined;
                const right = index === 2 ? 54 : undefined;
                return (
                  <MediaCard
                    key={card.label}
                    style={{ left, right, top: 382 + y, width: 306, height: 720 }}
                  >
                    <ProofMedia base={assetBase} name={media[card.media]} preferVideo={card.type === "video"} />
                    <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: "18px 14px", color: "white", background: INK, fontSize: 28, fontWeight: 950 }}>{card.label}</div>
                  </MediaCard>
                );
              })}
            </>
          );
        }}
      </Scene>

      <Scene start={38.6} end={48}>
        {(localFrame) => {
          const pulse = interpolate(localFrame % 36, [0, 18, 36], [1, 1.04, 1], {
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
            easing: Easing.bezier(0.45, 0, 0.55, 1),
          });
          return (
            <>
              <div
                style={{
                  position: "absolute",
                  left: 54,
                  top: 162,
                  right: 54,
                  fontSize: 62,
                  lineHeight: 1.1,
                  fontWeight: 950,
                  color: INK,
                }}
              >
                {copy.ctaHeadline.map((line) => (
                  <div key={line}>{line}</div>
                ))}
              </div>
              <div
                style={{
                  position: "absolute",
                  left: 64,
                  top: 360,
                  width: 340,
                  height: 520,
                  borderRadius: 32,
                  overflow: "hidden",
                  background: "white",
                  border: "3px solid #d8e3f8",
                  boxShadow: "0 24px 60px rgba(37,99,235,.16)",
                }}
              >
                <FitImg base={assetBase} name={media.input1} />
                <Pill orange style={{ left: 18, top: 18, fontSize: 24 }}>原图</Pill>
              </div>
              <div
                style={{
                  position: "absolute",
                  left: 438,
                  right: 54,
                  top: 332,
                  height: 610,
                  display: "grid",
                  gridTemplateColumns: "1.18fr 1fr",
                  gridTemplateRows: "1fr 1fr",
                  gap: 18,
                }}
              >
                {[media.output1, media.output2, media.output3, media.supportImage1].map((name, index) => (
                  <div
                    key={name}
                    style={{
                      gridRow: index === 0 ? "1 / 3" : undefined,
                      overflow: "hidden",
                      borderRadius: 28,
                      border: "3px solid #d8e3f8",
                      background: "white",
                      boxShadow: "0 18px 42px rgba(37,99,235,.15)",
                    }}
                  >
                    <FitImg base={assetBase} name={name} />
                  </div>
                ))}
              </div>
              <div
                style={{
                  position: "absolute",
                  left: 108,
                  right: 108,
                  top: 1010,
                  padding: 30,
                  borderRadius: 999,
                  background: ORANGE,
                  color: INK,
                  fontSize: 46,
                  textAlign: "center",
                  fontWeight: 950,
                  transform: `scale(${pulse})`,
                  boxShadow: "0 24px 52px rgba(255,138,0,.32)",
                }}
              >
                {cta}
              </div>
              <div
                style={{
                  position: "absolute",
                  left: 112,
                  right: 112,
                  top: 1188,
                  padding: "22px 28px",
                  borderRadius: 30,
                  background: INK,
                  color: "white",
                  fontSize: 34,
                  lineHeight: 1.22,
                  fontWeight: 950,
                  textAlign: "center",
                  boxShadow: "0 22px 52px rgba(17,24,39,.18)",
                }}
              >
                {copy.ctaSupportText}
              </div>
            </>
          );
        }}
      </Scene>

      <Caption segment={activeSegment} />
      <Audio src={asset(assetBase, "narration.wav")} />
    </AbsoluteFill>
  );
};

export const MaibeiProofVideo = ProductProofVertical;

export const defaultProductProofVideoProps: ProductProofVideoProps = {
  assetBase: "maibei-openmontage-handoff-proof",
  brand: DEFAULT_BRAND,
  title: "AI 已经重构 618 了，商家还卡在商品图拍摄排期里",
  cta: "上传一张商品图，先跑一套上新素材",
  durationSeconds: 48,
  segments: DEFAULT_SEGMENTS,
};

export const defaultMaibeiProofVideoProps: MaibeiProofVideoProps = defaultProductProofVideoProps;
