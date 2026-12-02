import { forwardRef } from 'react';
import { cn } from '../../lib/utils';
import { buttonSizes, buttonVariants } from './buttonVariants';

const Button = forwardRef(
  ({ className, variant = 'default', size = 'default', ...props }, ref) => (
    <button
      className={cn(
        'inline-flex items-center justify-center rounded-lg font-medium transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed',
        buttonVariants[variant],
        buttonSizes[size],
        className
      )}
      ref={ref}
      {...props}
    />
  )
);

Button.displayName = 'Button';

export { Button };
