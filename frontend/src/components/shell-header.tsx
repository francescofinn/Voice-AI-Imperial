"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { AudioLines, BookOpen, CircleHelp } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";

export function ShellHeader() {
  const path = usePathname();
  return (
    <header className="masthead">
      <div className="shell masthead-inner">
        <Link href="/" className="product" aria-label="Imperial College London, Policy Desk home">
          <Image className="imperial-mark" src="/imperial-logo.svg" alt="Imperial" width={141} height={16} priority />
          <span className="product-divider" aria-hidden="true" />
          <span className="product-name">Policy Desk</span>
        </Link>
        <nav className="navigation" aria-label="Main navigation">
          <Link href="/" aria-current={path === "/" ? "page" : undefined}><AudioLines size={17} />Assistant</Link>
          <Link href="/sources" aria-current={path === "/sources" ? "page" : undefined}><BookOpen size={17} />Source library</Link>
        </nav>
        <Dialog>
          <DialogTrigger className="about-button" aria-label="About this prototype"><CircleHelp size={18} /><span>About</span></DialogTrigger>
          <DialogContent className="about-dialog">
            <span className="dialog-icon"><AudioLines size={25} /></span>
            <DialogTitle>About Policy Desk</DialogTitle>
            <DialogDescription>A student-built prototype exploring how voice and text could help students find Imperial’s academic policies.</DialogDescription>
            <div className="about-details">
              <h3>Using this preview</h3>
              <p>Try the voice controls or submit a sample question. The voice session is simulated. Your microphone stays off and questions stay in this page’s memory until you leave or refresh it.</p>
              <h3>Finding policy guidance</h3>
              <p>The source library links directly to Imperial publications. This prototype gives no policy decisions or generated answers.</p>
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </header>
  );
}
