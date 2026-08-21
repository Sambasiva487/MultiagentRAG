/** Switch Component */

import { forwardRef, InputHTMLAttributes } from 'react';
import { cn } from '../../utils/helpers';

interface SwitchProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  description?: string;
}

export const Switch = forwardRef<HTMLInputElement, SwitchProps>(
  ({ label, description, className, id, ...props }, ref) => {
    const switchId = id || label?.toLowerCase().replace(/\s+/g, '-');

    return (
      <label className={cn('flex items-start gap-3 cursor-pointer', className)}>
        <div className="relative mt-1">
          <input
            ref={ref}
            type="checkbox"
            id={switchId}
            className="peer h-6 w-6 appearance-none rounded-full border-2 border-dark-300 bg-white transition-all duration-200 checked:border-primary-500 checked:bg-primary-600 checked:after:translate-x-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary-500/20 disabled:opacity-50 disabled:cursor-not-allowed dark:border-dark-600"
            {...props}
          />
          <span className="absolute top-1/2 left-1 -translate-y-1/2 h-4 w-4 rounded-full bg-white shadow-lg transition-transform duration-200 peer-checked:translate-x-full" aria-hidden="true" />
        </div>
        <div className="min-w-0">
          {label && (
            <span className="block text-sm font-medium text-dark-900 dark:text-dark-100 peer-disabled:opacity-50">{label}</span>
          )}
          {description && (
            <span className="block text-sm text-dark-500 dark:text-dark-400 mt-0.5">{description}</span>
          )}
        </div>
      </label>
    )
  }
);

Switch.displayName = 'Switch';