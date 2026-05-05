import React, { forwardRef } from "react";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  icon?: React.ReactNode;
  wrapperClassName?: string;
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ icon, wrapperClassName = "", className = "", ...props }, ref) => {
    if (icon) {
      return (
        <div className={`zeus-input-iconWrap ${wrapperClassName}`}>
          <span className="zeus-input-icon" aria-hidden="true">{icon}</span>
          <input
            ref={ref}
            className={`zeus-input ${className}`}
            {...props}
          />
        </div>
      );
    }
    return (
      <input
        ref={ref}
        className={`zeus-input ${className}`}
        {...props}
      />
    );
  }
);

Input.displayName = "ZeusInput";
export default Input;
