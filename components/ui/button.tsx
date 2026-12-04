"use client";

import Link from "next/link";
import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode, Ref } from "react";
import { cx } from "./cx";
import styles from "./button.module.css";

export type ButtonVariant = "primary" | "secondary" | "ghost";
export type ButtonSize = "sm" | "md" | "lg";

type CommonProps = {
  /** primary: the one main action in a view. Default: secondary. */
  variant?: ButtonVariant;
  /** sm 32px, md 36px (default), lg 40px. */
  size?: ButtonSize;
  /** Icon before the label. */
  icon?: ReactNode;
  /** Icon after the label, e.g. an arrow. */
  iconRight?: ReactNode;
  /** Full width. */
  block?: boolean;
  className?: string;
  children?: ReactNode;
};

export type ButtonAsButton = CommonProps &
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, keyof CommonProps> & {
    href?: undefined;
    ref?: Ref<HTMLButtonElement>;
  };

export type ButtonAsLink = CommonProps &
  Omit<AnchorHTMLAttributes<HTMLAnchorElement>, keyof CommonProps> & {
    /** Renders a link. Paths starting with "/" or "#" use Next's <Link>. */
    href: string;
    disabled?: boolean;
    ref?: Ref<HTMLAnchorElement>;
  };

export type ButtonProps = ButtonAsButton | ButtonAsLink;

function isInternal(href: string) {
  return href.startsWith("/") || href.startsWith("#");
}

/**
 * The one button for the site. Renders <button>, or a link when `href` is set.
 *
 *   <Button variant="primary" onClick={save}>Save</Button>
 *   <Button href="/dashboard" variant="primary" iconRight={<ArrowRight />}>Open dashboard</Button>
 */
export function Button(props: ButtonProps & { iconOnly?: boolean }) {
  const {
    variant,
    size,
    icon,
    iconRight,
    block,
    className,
    children,
    iconOnly,
    ...rest
  } = props;
  const classes = cx(
    styles.button,
    styles[variant ?? "secondary"],
    size === "sm" && styles.sm,
    size === "lg" && styles.lg,
    block && styles.block,
    iconOnly && styles.icon,
    className,
  );
  const content = (
    <>
      {icon}
      {children}
      {iconRight}
    </>
  );

  if (typeof rest.href === "string") {
    const { href, disabled, ref, onClick, target, rel, ...anchor } = rest as ButtonAsLink;
    const shared = {
      ...anchor,
      className: classes,
      "aria-disabled": disabled || undefined,
      tabIndex: disabled ? -1 : anchor.tabIndex,
      onClick: disabled ? (event: React.MouseEvent<HTMLAnchorElement>) => event.preventDefault() : onClick,
    };
    if (isInternal(href)) {
      return (
        <Link ref={ref} href={href} target={target} rel={rel} {...shared}>
          {content}
        </Link>
      );
    }
    const external = /^https?:/.test(href);
    return (
      <a
        ref={ref}
        href={href}
        target={target ?? (external ? "_blank" : undefined)}
        rel={rel ?? (external ? "noreferrer" : undefined)}
        {...shared}
      >
        {content}
      </a>
    );
  }

  const { type = "button", disabled, ref, ...button } = rest as ButtonAsButton;
  return (
    <button
      ref={ref}
      type={type}
      className={classes}
      disabled={disabled}
      {...button}
    >
      {content}
    </button>
  );
}

export type IconButtonProps = Omit<ButtonProps, "children" | "icon" | "iconRight"> & {
  /** Accessible name; also shown as a tooltip. Required. */
  label: string;
  /** The icon to show. */
  children: ReactNode;
};

/**
 * A square button with only an icon. Default variant: ghost.
 *
 *   <IconButton label="Copy access code" onClick={copy}><Copy /></IconButton>
 */
export function IconButton({ label, children, variant = "ghost", ...rest }: IconButtonProps) {
  return (
    <Button
      {...(rest as ButtonProps)}
      variant={variant}
      iconOnly
      aria-label={label}
      title={label}
      icon={children}
    />
  );
}
