import React from "react";

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  rounded?: "xl" | "2xl";
  hoverable?: boolean;
}

export const Card: React.FC<CardProps> = ({
  className = "",
  rounded = "2xl",
  hoverable = false,
  children,
  ...props
}) => {
  const roundedClass = rounded === "2xl" ? "rounded-2xl" : "rounded-xl";
  const hoverClass = hoverable
    ? "transition-all duration-200 hover:shadow-md hover:border-[#6D4FD3]/30"
    : "shadow-xs";

  return (
    <div
      className={`bg-white border border-[#E3E1F1] ${roundedClass} ${hoverClass} ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};

export const CardHeader: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className = "",
  children,
  ...props
}) => (
  <div
    className={`flex items-center justify-between p-5 pb-3 border-b border-[#E3E1F1]/50 ${className}`}
    {...props}
  >
    {children}
  </div>
);

export const CardTitle: React.FC<React.HTMLAttributes<HTMLHeadingElement>> = ({
  className = "",
  children,
  ...props
}) => (
  <h3
    className={`text-base font-semibold text-[#0F1222] tracking-tight ${className}`}
    {...props}
  >
    {children}
  </h3>
);

export const CardDescription: React.FC<React.HTMLAttributes<HTMLParagraphElement>> = ({
  className = "",
  children,
  ...props
}) => (
  <p className={`text-xs text-[#5B607A] mt-0.5 ${className}`} {...props}>
    {children}
  </p>
);

export const CardContent: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className = "",
  children,
  ...props
}) => (
  <div className={`p-5 ${className}`} {...props}>
    {children}
  </div>
);

export const CardFooter: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className = "",
  children,
  ...props
}) => (
  <div
    className={`p-5 pt-3 border-t border-[#E3E1F1]/50 flex items-center justify-between ${className}`}
    {...props}
  >
    {children}
  </div>
);
