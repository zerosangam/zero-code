#include <stdio.h>

int main()
{
    int a;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i=0;
    while (i<=a)
    {
        if (i==50)
        {
            break;
        }
        printf("%d \n",i);
        i++;
    }
    
    return 0;
}