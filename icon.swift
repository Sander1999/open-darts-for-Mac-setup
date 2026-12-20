import AppKit
let out=URL(fileURLWithPath:CommandLine.arguments[1])
func rgb(_ n:UInt32)->NSColor{
    NSColor(srgbRed:CGFloat(n >> 16)/255,green:CGFloat((n >> 8)&255)/255,blue:CGFloat(n&255)/255,alpha:1)
}
for n in [16,32,128,256,512]{
    for scale in [1,2]{
        let size=n*scale
        let image=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:size,pixelsHigh:size,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
        let ctx=NSGraphicsContext(bitmapImageRep:image)!
        NSGraphicsContext.current=ctx
        ctx.cgContext.scaleBy(x:CGFloat(size)/512,y:CGFloat(size)/512)
        let bounds=NSRect(x:37,y:37,width:438,height:438)
        let bg=NSBezierPath(roundedRect:bounds,xRadius:100,yRadius:100)
        NSGradient(starting:rgb(0x0B2538),ending:rgb(0x14505F))!.draw(in:bg,angle:83)
        func layer(_ base:CGFloat,_ color:UInt32){
            let path=NSBezierPath()
            path.move(to:.init(x:88,y:base+82))
            path.curve(to:.init(x:424,y:base+131),controlPoint1:.init(x:252,y:base+180),controlPoint2:.init(x:272,y:base+22))
            path.line(to:.init(x:424,y:base+70))
            path.curve(to:.init(x:88,y:base+21),controlPoint1:.init(x:272,y:base-28),controlPoint2:.init(x:252,y:base+118))
            path.close()
            rgb(color).setFill();path.fill()
        }
        layer(71,0xF5B565);layer(148,0x53D5BA)
        let arrow=NSBezierPath()
        arrow.move(to:.init(x:250,y:394));arrow.line(to:.init(x:250,y:283))
        arrow.move(to:.init(x:191,y:338));arrow.line(to:.init(x:250,y:281));arrow.line(to:.init(x:309,y:338))
        arrow.lineWidth=28;arrow.lineJoinStyle = .round;arrow.lineCapStyle = .round
        rgb(0xF2FFFD).setStroke();arrow.stroke()
        NSGraphicsContext.current=nil
        let stamp="icon_\(n)x\(n)"+(scale==1 ? "":"@2x")+".png"
        try image.representation(using:.png,properties:[:])!.write(to:out.appendingPathComponent(stamp))
    }
}
