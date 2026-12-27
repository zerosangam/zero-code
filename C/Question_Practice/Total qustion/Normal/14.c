#include <stdio.h>

int main()
{
    int a, b, c;
    printf("Enter 1 number : ");
    scanf("%d", &a);
    printf("Enter 2 number : ");
    scanf("%d", &b);
    printf("Enter 3 number : ");
    scanf("%d", &c);
    if (a>=b && a>=c)
    {
        printf("%d is big number\n",a);
    }
    else if (c>=b && c>=a)
    {
        printf("%d is big number\n",c);
    }
    else
        printf("%d is big number\n",b);

    


    return 0;
}